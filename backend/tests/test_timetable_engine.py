import io
from datetime import date, timedelta

import openpyxl

from app.models import User
from app.services.timetable_service import sync_master_timetable
from tests.conftest import register_and_auth


def _make_v2_workbook() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Timetable"
    ws.append(["Day", "Start Time", "End Time", "Activity", "Category", "Priority", "Recurring"])
    ws.append(["Daily", "09:00", "10:00", "Brand New Routine", "AI/ML Project Development", "High", "Daily"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_timetable_versioning_preserves_history_and_supports_edits(client, db_session):
    headers = register_and_auth(client, email="tt@example.com")
    today = date.today()
    tomorrow = today + timedelta(days=1)

    # Initial owner registration auto-synced master_timetable.xlsx v1 (13 activities)
    daily_today = client.get(f"/api/timetable/daily?target_date={today.isoformat()}", headers=headers)
    assert daily_today.status_code == 200
    assert daily_today.json()["version"]["version_number"] == 1
    items = daily_today.json()["items"]
    assert len(items) == 13
    assert items[0]["activity"]["activity_name"] == "Morning setup"

    # Start and complete a session on v1
    first_id = items[0]["activity"]["id"]
    sess = client.post("/api/sessions/start", headers=headers, json={"activity_id": first_id, "schedule_date": today.isoformat()}).json()
    client.post(f"/api/sessions/{sess['id']}/stop", headers=headers, json={})
    client.post(
        f"/api/reports/session/{sess['id']}",
        headers=headers,
        json={
            "accomplished": "Prepared desk",
            "completion_status": "Fully completed",
            "productivity_rating": 5,
            "distractions": "No distractions",
        },
    )

    # Simulate modifying master_timetable.xlsx effective tomorrow
    user = db_session.query(User).filter(User.email == "tt@example.com").first()
    res = sync_master_timetable(
        db_session,
        user,
        file_bytes=_make_v2_workbook(),
        filename="master_timetable.xlsx",
        effective_from=tomorrow,
    )
    assert res.synced is True
    assert res.version.version_number == 2

    # Today still shows v1 + completed report intact
    today_after = client.get(f"/api/timetable/daily?target_date={today.isoformat()}", headers=headers).json()
    assert today_after["version"]["version_number"] == 1
    assert today_after["progress"]["completed_count"] == 1

    # Tomorrow uses v2
    tom_sched = client.get(f"/api/timetable/daily?target_date={tomorrow.isoformat()}", headers=headers).json()
    assert tom_sched["version"]["version_number"] == 2
    assert len(tom_sched["items"]) == 1
    assert tom_sched["items"][0]["activity"]["activity_name"] == "Brand New Routine"

    # Historical sessions preserved
    hist = client.get("/api/sessions/history", headers=headers).json()
    assert len(hist) == 1
    assert hist[0]["activity_title"] == "Morning setup"
    assert hist[0]["completion_report"]["accomplished"] == "Prepared desk"

    # Skip activity for today only
    second_id = items[1]["activity"]["id"]
    skip = client.post(f"/api/timetable/activities/{second_id}/skip?schedule_date={today.isoformat()}", headers=headers)
    assert skip.status_code == 200
    today_skipped = client.get(f"/api/timetable/daily?target_date={today.isoformat()}", headers=headers).json()
    assert today_skipped["items"][1]["status"] == "skipped"
