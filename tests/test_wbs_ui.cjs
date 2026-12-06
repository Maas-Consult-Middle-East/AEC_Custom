// Run with node tests/test_wbs_ui.cjs. No browser or live site required.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
let dialog;
const handlers = {};
const rows = {one:{doctype:'Supervisor Attendance Line',name:'one',wbs:'OLD'},two:{doctype:'Supervisor Attendance Line',name:'two',wbs:''}};
const context = vm.createContext({console, __:s=>s, locals:{'Supervisor Attendance Line':rows}, frappe:{
    ui:{form:{on:(doctype,events)=>Object.assign(handlers[doctype]??={},events)},
        Dialog: class {constructor(options){Object.assign(this,options);this.values={};dialog=this;}get_value(k){return this.values[k];}set_value(k,v){this.values[k]=v;}show(){}hide(){this.hidden=true;}}},
    db:{get_value:async(dt,name)=>({message:{project:name==='OLD'?'PROJ-B':'PROJ-A',is_manpower:1,is_group:0,disabled:0}})},
    model:{set_value:async(dt,name,field,value)=>{rows[name][field]=value;}},
    meta:{get_docfield:()=>({})}, msgprint(){},show_alert(){}
}});
const sheetJs='aec_custom/aec_custom/doctype/supervisor_attendance_sheet/supervisor_attendance_sheet.js';
vm.runInContext(fs.readFileSync(path.join(root,sheetJs),'utf8'),context);
function plain(value){return JSON.parse(JSON.stringify(value));}
const queries={};
const frm={doc:{project:'PROJ-A',wbs:null,employee:Object.values(rows)},set_query(...args){queries[args.slice(0,-1).join(':')]=args.at(-1);},
    async set_value(k,v){this.doc[k]=v;},refresh_field(){},dirty(){this.dirtied=true;}};
(async()=>{
    handlers['Supervisor Attendance Sheet'].setup(frm);
    assert.deepEqual(plain(queries['wbs:employee']().filters),{project:'PROJ-A',is_manpower:1,disabled:0});
    frm.doc.project='';assert.deepEqual(plain(queries.wbs().filters),{name:['=','']});
    frm.doc.project='PROJ-A';await vm.runInContext('clear_foreign_attendance_wbs',context)(frm);assert.equal(rows.one.wbs,'');
    vm.runInContext('bulk_wbs',context)(frm);
    const project=dialog.fields.find(f=>f.fieldname==='project');const wbs=dialog.fields.find(f=>f.fieldname==='wbs');
    dialog.values={project:'PROJ-B',wbs:'OLD'};project.onchange();assert.equal(dialog.values.wbs,'');
    assert.equal(wbs.get_query().filters.project,'PROJ-B');assert.equal(wbs.get_query().filters.is_manpower,1);
    await dialog.primary_action({project:'PROJ-A',wbs:'MANPOWER-A'});
    assert.equal(frm.doc.project,'PROJ-A');assert.equal(rows.one.wbs,'MANPOWER-A');assert.equal(rows.two.wbs,'MANPOWER-A');assert.equal(frm.dirtied,true);
    vm.runInContext(fs.readFileSync(path.join(root,'aec_custom/public/js/purchase_order.js'),'utf8'),context);
    assert.deepEqual(plain(vm.runInContext('purchase_wbs_filters("PROJ-A")',context)),{project:'PROJ-A',release:['>',0],disabled:0});
    assert.deepEqual(plain(vm.runInContext('purchase_wbs_filters("")',context)),{name:['=','']});
    frm.fields_dict={wbs:{},custom_wbs:{}};
    context.locals['Purchase Order Item']={po:{project:'PROJ-B'}};
    vm.runInContext('setup_wbs_queries',context)(frm);
    assert.equal(queries['custom_wbs:items'](frm.doc,'Purchase Order Item','po').filters.project,'PROJ-B');
    assert.equal(queries.wbs().filters.project,'PROJ-A');
    vm.runInContext(fs.readFileSync(path.join(root,'aec_custom/aec_custom/doctype/wbs/wbs.js'),'utf8'),context);
    frm.doc.name='WBS-SELF';handlers.WBS.setup(frm);
    assert.deepEqual(plain(queries.parent_wbs().filters),{project:'PROJ-A',is_group:1,disabled:0,name:['!=','WBS-SELF']});
    frm.doc.project='';assert.deepEqual(plain(queries.parent_wbs().filters),{name:['=','']});
    console.log('UI checks passed: manpower/project filters, empty-project guard, project change, bulk project-first selection, persistent row updates, purchase filters.');
})().catch(error=>{console.error(error);process.exitCode=1;});
