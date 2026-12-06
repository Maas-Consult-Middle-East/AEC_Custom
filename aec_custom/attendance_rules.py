"""Attendance interval rules, independent of Frappe and its database."""
from datetime import date, datetime, time, timedelta


def attendance_datetime(value, time_value, sheet_date):
    if value:
        stamp = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
        if stamp.tzinfo is not None:
            raise ValueError("Use site-local datetimes without timezone offsets")
        return stamp
    if time_value is None or time_value == "" or not sheet_date:
        return None
    day = sheet_date if isinstance(sheet_date, date) else date.fromisoformat(str(sheet_date))
    if isinstance(time_value, timedelta):
        if not 0 <= time_value.total_seconds() < 86400:
            raise ValueError("Time must be within one day")
        return datetime.combine(day, time()) + time_value
    clock = time_value if isinstance(time_value, time) else time.fromisoformat(str(time_value))
    return datetime.combine(day, clock)


def attendance_period(row, sheet_date):
    start = attendance_datetime(row.get("check_in"), row.get("check_in_time"), sheet_date)
    end = attendance_datetime(row.get("check_out"), row.get("check_out_time"), sheet_date)
    if end and not start:
        raise ValueError("Check In is required before Check Out")
    if start and end and end <= start:
        raise ValueError("Check Out must be after Check In")
    return (start, end) if start else None


def periods_overlap(first, second):
    """Half-open periods: adjacent shifts are allowed; an open IN stays occupied."""
    a, b = first
    c, d = second
    return (d is None or a < d) and (b is None or c < b)
