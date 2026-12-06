"""Portable business-rule/controller tests; no live Frappe site is modified."""
import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aec_custom.attendance_rules import attendance_period, periods_overlap


class Record:
    def __init__(self, **values):
        self.__dict__.update(values)
    def __getattr__(self, key):
        return None
    def get(self, key, default=None):
        return self.__dict__.get(key, default)
    def set(self, key, value):
        setattr(self, key, value)


class FakeDocument(Record):
    def get_doc_before_save(self):
        return self._old
    def check_permission(self, permission):
        pass
    def save(self):
        self.validate()


def controller(path, name):
    frappe = types.ModuleType('frappe')
    frappe._ = lambda text: text
    frappe.whitelist = lambda *a, **kw: (lambda fn: fn)
    frappe.PermissionError = PermissionError
    def throw(message, exc=ValueError):
        raise exc(message)
    frappe.throw = throw
    frappe.db = MagicMock()
    frappe.db.sql.return_value = []
    frappe.db.exists.return_value = False
    frappe.get_all = MagicMock(return_value=[])
    frappe.session = Record(user='test-user')
    frappe.has_permission = lambda *args: True
    model = types.ModuleType('frappe.model.document'); model.Document = FakeDocument
    utils = types.ModuleType('frappe.utils')
    utils.cint = lambda value: int(value or 0)
    utils.getdate = lambda value: value
    utils.nowdate = lambda: '2026-12-06'
    nested = types.ModuleType('frappe.utils.nestedset'); nested.NestedSet = FakeDocument
    spec = importlib.util.spec_from_file_location(name, ROOT/path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {'frappe':frappe, 'frappe.model.document':model,
                                 'frappe.utils':utils, 'frappe.utils.nestedset':nested}):
        spec.loader.exec_module(module)
    return module, frappe


def row(employee='EMP-1', start='08:00', end='12:00', **extra):
    values = dict(name='line-1', idx=1, employee=employee, wbs='WBS-A',
                  check_in_time=start, check_out_time=end, check_in=None, check_out=None,
                  in_checkin_ref=None, out_checkin_ref=None, post_status='Not Posted', hours=0)
    values.update(extra)
    return Record(**values)


class IntervalRules(unittest.TestCase):
    def period(self, start, end):
        return attendance_period({'check_in_time':start,'check_out_time':end}, '2026-12-06')
    def test_overlap_matrix(self):
        baseline = self.period('08:00','12:00')
        for start, end, expected in [('08:00','12:00',True),('09:00','11:00',True),
                                    ('07:00','13:00',True),('11:00','13:00',True),
                                    ('12:00','16:00',False),('04:00','08:00',False),
                                    ('12:01','16:00',False),('07:00',None,True),
                                    ('12:00',None,False)]:
            with self.subTest(start=start,end=end):
                other = self.period(start,end)
                self.assertEqual(periods_overlap(baseline,other),expected)
                self.assertEqual(periods_overlap(other,baseline),expected)
    def test_overnight_actual_datetimes(self):
        night = attendance_period({'check_in':'2026-12-06 22:00','check_out':'2026-12-07 06:00'},None)
        next_shift = attendance_period({'check_in':'2026-12-07 05:00','check_out':'2026-12-07 09:00'},None)
        self.assertTrue(periods_overlap(night,next_shift))
    def test_database_time_values_and_midnight(self):
        start,end = attendance_period({'check_in_time':timedelta(0),'check_out_time':timedelta(hours=4)},'2026-12-06')
        self.assertEqual((end-start).total_seconds(),14400)
    def test_invalid_and_incomplete_periods(self):
        for start,end in [('09:00','09:00'),('09:00','08:00'),(None,'12:00')]:
            with self.subTest(start=start,end=end), self.assertRaises(ValueError):
                self.period(start,end)
        self.assertIsNone(self.period(None,None))


class AttendanceController(unittest.TestCase):
    def setUp(self):
        path='aec_custom/aec_custom/doctype/supervisor_attendance_sheet/supervisor_attendance_sheet.py'
        self.module,self.frappe=controller(path,'test_attendance_controller')
        self.frappe.db.get_value.return_value=Record(project='PROJ-A',is_manpower=1,is_group=0,disabled=0)
    def sheet(self, rows=None, **values):
        data=dict(name='SHEET-1',project='PROJ-A',sheet_date='2026-12-06',supervisor='SUP-1',
                  wbs=None,status='Draft',employee=rows or [row()],flags=Record())
        data.update(values)
        return self.module.SupervisorAttendanceSheet(**data)
    def test_rejects_overlap_on_same_sheet(self):
        with self.assertRaisesRegex(ValueError,'overlapping'):
            self.sheet([row(),row(start='11:00',end='15:00',name='line-2',idx=2)]).validate()
    def test_allows_adjacent_periods_and_different_employees(self):
        sheet=self.sheet([row(),row(start='12:00',end='16:00',name='line-2',idx=2),row(employee='EMP-2',name='line-3',idx=3)])
        sheet.validate()
        self.assertEqual([r.hours for r in sheet.employee],[4,4,4])
    def test_rejects_other_sheet_overlap_and_locks_employee(self):
        saved=row(start='11:00',end='14:00',parent='OTHER')
        self.frappe.db.sql.side_effect=lambda sql,*a,**kw: [saved] if 'tabSupervisor Attendance Line' in sql else []
        self.frappe.db.get_value.side_effect=lambda dt,*a,**kw: '2026-12-06' if dt=='Supervisor Attendance Sheet' else Record(project='PROJ-A',is_manpower=1,is_group=0,disabled=0)
        with self.assertRaisesRegex(ValueError,'another attendance sheet'):
            self.sheet().validate()
        self.assertIn('tabEmployee',self.frappe.db.sql.call_args_list[0].args[0])
        self.assertIn('FOR UPDATE',self.frappe.db.sql.call_args_list[1].args[0])
    def test_rejects_material_wrong_project_and_completed_wbs(self):
        for field,value in [('is_manpower',0),('project','PROJ-B'),('disabled',1)]:
            wbs=Record(project='PROJ-A',is_manpower=1,is_group=0,disabled=0);setattr(wbs,field,value)
            self.frappe.db.get_value.return_value=wbs
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,'Manpower'):
                self.sheet().validate()
    def test_manpower_group_is_selectable_as_requested(self):
        self.frappe.db.get_value.return_value=Record(project='PROJ-A',is_manpower=1,is_group=1,disabled=0)
        self.sheet().validate()
    def test_successful_post_creates_one_pair_and_marks_sheet(self):
        sheet=self.sheet()
        punches=[]
        def get_doc(doctype,*args):
            if isinstance(doctype,str):return sheet
            punch=Record(**doctype,name='PUNCH-'+str(len(punches)+1))
            punch.insert=MagicMock();punches.append(punch);return punch
        self.frappe.get_doc=get_doc
        result=self.module.post_supervisor_attendance('SHEET-1')
        self.assertEqual(result['posted_rows'],1)
        self.assertEqual([p.log_type for p in punches],['IN','OUT'])
        self.assertEqual(sheet.employee[0].in_checkin_ref,'PUNCH-1')
        self.assertEqual(sheet.employee[0].out_checkin_ref,'PUNCH-2')
        self.assertEqual(sheet.status,'Posted')
        for punch in punches:punch.insert.assert_called_once_with()
        self.frappe.db.commit.assert_not_called()
    def test_existing_punch_blocks_batch_before_insert(self):
        self.frappe.get_doc=MagicMock(return_value=self.sheet())
        self.frappe.db.exists.return_value=True
        with self.assertRaisesRegex(ValueError,'already exists'):
            self.module.post_supervisor_attendance('SHEET-1')
        self.assertEqual(self.frappe.get_doc.call_count,1)
    def test_complete_batch_required_before_any_punch_is_created(self):
        sheet=self.sheet([row(),row(employee='EMP-2',end=None,name='line-2',idx=2)])
        self.frappe.get_doc=MagicMock(return_value=sheet)
        with self.assertRaisesRegex(ValueError,'required before posting'):
            self.module.post_supervisor_attendance('SHEET-1')
        self.assertEqual(self.frappe.get_doc.call_count,1)
        self.frappe.db.commit.assert_not_called()
    def test_post_retry_does_not_create_more_checkins(self):
        sheet=self.sheet(status='Posted');self.frappe.get_doc=MagicMock(return_value=sheet)
        result=self.module.post_supervisor_attendance('SHEET-1')
        self.assertEqual(result['posted_rows'],0)
        self.assertEqual(self.frappe.get_doc.call_count,1)
    def test_posted_history_cannot_be_deleted_to_bypass_overlap_checks(self):
        self.sheet().on_trash()
        for sheet in [self.sheet(status='Posted'), self.sheet([row(in_checkin_ref='OLD-IN')])]:
            with self.assertRaisesRegex(ValueError,'cannot be deleted'):
                sheet.on_trash()
    def test_legacy_partial_post_requires_review(self):
        self.frappe.get_doc=MagicMock(return_value=self.sheet([row(in_checkin_ref='OLD-IN')]))
        with self.assertRaisesRegex(ValueError,'legacy'):
            self.module.post_supervisor_attendance('SHEET-1')
    def test_cannot_manually_mark_posted(self):
        with self.assertRaisesRegex(ValueError,'Use Post Attendance'):
            self.sheet(status='Posted').validate()
    def test_posted_sheet_is_immutable_but_equivalent_time_types_are_allowed(self):
        old=self.sheet(status='Posted');old.employee[0].check_in_time=timedelta(hours=8)
        current=self.sheet(status='Posted',_old=old)
        current.validate()
        current.employee[0].check_in_time='09:00'
        with self.assertRaisesRegex(ValueError,'cannot be changed'):
            current.validate()


class ProjectControls(unittest.TestCase):
    def test_wbs_inherits_parent_project_and_rejects_cross_project(self):
        module,frappe=controller('aec_custom/aec_custom/doctype/wbs/wbs.py','test_wbs_controller')
        frappe.db.get_value.return_value=Record(project='PROJ-A',is_group=1)
        child=module.WBS(name='CHILD',parent_wbs='ROOT',project=None,budget=100,release=20)
        child.validate();self.assertEqual(child.project,'PROJ-A')
        child.project='PROJ-B'
        with self.assertRaisesRegex(ValueError,'same Project'):child.validate()
    def test_wbs_requires_project_and_preserves_child_project(self):
        module,frappe=controller('aec_custom/aec_custom/doctype/wbs/wbs.py','test_wbs_root')
        root=module.WBS(name='ROOT',project=None,parent_wbs=None,budget=100,release=20)
        with self.assertRaisesRegex(ValueError,'Select a Project'):root.validate()
        root.project='PROJ-A';frappe.get_all.return_value=[Record(project='PROJ-B')]
        with self.assertRaisesRegex(ValueError,'child WBS'):root.validate()
    def test_purchase_links_respect_item_or_header_project(self):
        module,frappe=controller('aec_custom/events/purchase_order.py','test_purchase_controller')
        frappe.db.get_value.side_effect=lambda dt,name,*a: {'WBS-A':'PROJ-A','WBS-B':'PROJ-B'}[name]
        doc=Record(project='PROJ-A',items=[Record(project='PROJ-B',custom_wbs='WBS-B')])
        module.validate_wbs_project(doc)
        doc.items[0].custom_wbs='WBS-A'
        with self.assertRaisesRegex(ValueError,'Project'):module.validate_wbs_project(doc)
    def test_schema_defaults_do_not_reclassify_existing_wbs(self):
        path=ROOT/'aec_custom/aec_custom/doctype/wbs/wbs.json'
        data=json.loads(path.read_text(encoding='utf-8'))
        fields={f['fieldname']:f for f in data['fields']}
        self.assertEqual(fields['is_manpower']['default'],'0')
        self.assertEqual(fields['project']['options'],'Project')
        self.assertEqual(len(fields),len(data['fields']))


if __name__=='__main__':
    unittest.main()
