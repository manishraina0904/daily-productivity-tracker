import datetime as dt
import io

import openpyxl

from app.services.excel_service import (
    build_template_workbook_bytes,
    normalize_time_value,
    parse_master_excel_workbook,
)


def _make_custom_workbook() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "MySchedule"
    ws.append(["My Personal Timetable 2026"])
    ws.append([])
    ws.append(["Weekday", "From", "To", "Task", "Group", "Instructions", "Importance", "Deliverable", "Length", "Repeat"])
    ws.append(["Mon", "9:00 AM", "10:00 AM", "Deep Coding", "Project", "Build backend", "High", "PR merged", "60 min", "Daily"])
    ws.append(["Mon", dt.time(10, 0), dt.time(11, 0), "Lunch Prep", "Break", "Eat well", "Low", "Meal", "60 min", "Daily"])
    # Duplicate identical row should be deduplicated automatically
    ws.append(["Mon", "9:00 AM", "10:00 AM", "Deep Coding", "Project", "Build backend", "High", "PR merged", "60 min", "Daily"])
    # Invalid time row flagged with error
    ws.append(["Mon", "25:99", "12:00", "Broken Time Task", "Learning", "Invalid", "Medium", "None", "30 min", "Daily"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_time_normalization():
    assert normalize_time_value("9:05 AM") == "09:05"
    assert normalize_time_value("2:30 pm") == "14:30"
    assert normalize_time_value("12:00 AM") == "00:00"
    assert normalize_time_value("12:00 PM") == "12:00"
    assert normalize_time_value(dt.time(16, 45)) == "16:45"
    assert normalize_time_value(0.5) == "12:00"
    assert normalize_time_value("25:00") is None


def test_master_excel_parser_deduplication_and_validation():
    # Template workbook parses cleanly (ignoring Instructions sheet)
    tmpl = build_template_workbook_bytes()
    parsed_tmpl = parse_master_excel_workbook(tmpl, "master_timetable.xlsx")
    assert parsed_tmpl.valid_count == 12
    assert parsed_tmpl.error_count == 0
    assert parsed_tmpl.sheets_processed == ["Timetable"]

    # Custom workbook with offset header row, duplicate row, and invalid time
    wb_bytes = _make_custom_workbook()
    parsed = parse_master_excel_workbook(wb_bytes, "custom.xlsx")
    assert parsed.valid_count == 2  # Duplicate skipped, invalid flagged
    assert parsed.error_count == 1
    assert any("Duplicate activity" in w for w in parsed.global_warnings)


def test_user_master_timetable_hours_what_to_do_and_weekly_focus():
    from app.config import get_settings
    from app.services.excel_service import extract_weekly_focus, read_master_timetable_file

    raw_bytes, name = read_master_timetable_file(get_settings().master_timetable_path)
    parsed = parse_master_excel_workbook(raw_bytes, name)
    assert parsed.valid_count == 13
    assert parsed.error_count == 0
    assert parsed.warning_count == 0
    total_minutes = sum(r.planned_duration_minutes for r in parsed.rows)
    assert total_minutes == 750  # 12.5 hours

    wf = extract_weekly_focus(raw_bytes, name)
    assert wf["Monday"]["interview_prep_focus"] == "Python + DSA"
    assert wf["Sunday"]["project_focus"] == "No coding required"
