import io
from datetime import date, timedelta

import openpyxl

from app.models import User
from app.services.timetable_service import sync_master_timetable
from tests.conftest import register_and_auth


def _make_full_year_workbook() -> bytes:
    wb = openpyxl.Workbook()
    ws_q1 = wb.active
    ws_q1.title = "Q1_Schedule"
    ws_q1.append(["Date", "Start Time", "End Time", "Activity", "Category", "Description", "Priority", "Expected Output", "Notes"])
    ws_q1.append(["2026-01-01", "09:00", "11:00", "New Year Planning", "Personal Development", "Annual roadmap", "High", "2026 Plan", "Day 1"])
    ws_q1.append(["2026-02-14", "14:00", "16:00", "AI Architecture", "AI/ML Project Development", "Design RAG", "High", "Spec", "Feb task"])
    ws_q1.append(["2026-03-20", "23:00", "01:00", "Late Night Deployment", "AI/ML Project Development", "Deploy release", "High", "Live build", "Crosses midnight"])

    wb.create_sheet("Empty_Notes")

    ws_q4 = wb.create_sheet("Q4_Schedule")
    ws_q4.append(["Date", "Start Time", "End Time", "Activity", "Category", "Description", "Priority", "Expected Output", "Notes"])
    ws_q4.append(["2026-10-10", "10:00", "12:00", "Claude Certification", "Claude Courses & Certification", "Module 5", "High", "Quiz passed", "Q4"])
    ws_q4.append(["2026-12-25", "18:00", "19:30", "Year End Review", "Personal Development", "Reflect", "Medium", "Summary", "Dec 25"])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_full_year_multisheet_sync_download_and_restore(client, db_session):
    headers = register_and_auth(client, email="fullyear@example.com")
    user = db_session.query(User).filter(User.email == "fullyear@example.com").first()

    wb1_bytes = _make_full_year_workbook()
    sync_res = sync_master_timetable(
        db_session,
        user,
        force=True,
        file_bytes=wb1_bytes,
        filename="master_full_year_2026.xlsx",
        effective_from=date(2026, 1, 1),
    )
    assert sync_res.synced is True
    v_id = sync_res.version.id
    assert sync_res.version.has_stored_file is True
    assert sync_res.version.unique_dates_count == 5

    # Download exact stored Excel file from database
    dl = client.get(f"/api/timetable/versions/{v_id}/download", headers=headers)
    assert dl.status_code == 200
    assert dl.content == wb1_bytes

    # Date-based navigation across the full year
    jan1 = client.get("/api/timetable/daily?target_date=2026-01-01", headers=headers).json()
    assert len(jan1["items"]) == 1
    assert jan1["items"][0]["activity"]["activity_name"] == "New Year Planning"

    oct10 = client.get("/api/timetable/daily?target_date=2026-10-10", headers=headers).json()
    assert len(oct10["items"]) == 1
    assert oct10["items"][0]["activity"]["activity_name"] == "Claude Certification"

    # Date with no tasks returns 0 items (never invents tasks)
    unsched = client.get("/api/timetable/daily?target_date=2026-06-15", headers=headers).json()
    assert len(unsched["items"]) == 0

    # Restore v1 (which was auto-synced from master_timetable.xlsx)
    versions = client.get("/api/timetable/versions", headers=headers).json()
    v1_id = next(v["id"] for v in versions if v["version_number"] == 1)
    restored = client.post(f"/api/timetable/versions/{v1_id}/activate", headers=headers).json()
    assert restored["is_active"] is True


def test_full_365_day_12_month_workbook_sync(client, db_session):
    headers = register_and_auth(client, email="year365@example.com")
    user = db_session.query(User).filter(User.email == "year365@example.com").first()

    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    sheets_by_month = {}
    for m in range(1, 13):
        ws = wb.create_sheet(date(2026, m, 1).strftime("%B"))
        ws.append(["Date", "Start Time", "End Time", "Activity", "Category", "Priority"])
        sheets_by_month[m] = ws

    cur = date(2026, 1, 1)
    while cur <= date(2026, 12, 31):
        ws = sheets_by_month[cur.month]
        ws.append([cur.isoformat(), "09:00", "10:30", f"Morning Focus {cur.isoformat()}", "AI/ML Project Development", "High"])
        ws.append([cur.isoformat(), "11:00", "12:00", f"Job Outreach {cur.isoformat()}", "Career & Job Search", "Medium"])
        ws.append([cur.isoformat(), "14:00", "16:00", f"Deep Study {cur.isoformat()}", "Claude Courses & Certification", "High"])
        cur += timedelta(days=1)

    buf = io.BytesIO()
    wb.save(buf)

    res = sync_master_timetable(
        db_session,
        user,
        force=True,
        file_bytes=buf.getvalue(),
        filename="year_365_2026.xlsx",
        effective_from=date(2026, 1, 1),
    )
    assert res.synced is True
    assert res.version.activity_count == 1095
    assert res.version.unique_dates_count == 365

    may5 = client.get("/api/timetable/daily?target_date=2026-05-05", headers=headers).json()
    assert [i["activity"]["activity_name"] for i in may5["items"]] == [
        "Morning Focus 2026-05-05",
        "Job Outreach 2026-05-05",
        "Deep Study 2026-05-05",
    ]
    yr = client.get("/api/timetable/year?year=2026", headers=headers).json()
    assert len(yr["days"]) == 365
    assert all(d["activity_count"] == 3 for d in yr["days"])
