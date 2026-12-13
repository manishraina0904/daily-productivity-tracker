from datetime import date, timedelta

from app.config import normalize_database_url
from app.models import User
from app.services.timetable_service import sync_master_timetable
from tests.conftest import register_and_auth


def test_master_sync_idempotency_and_removed_upload_endpoints(client, db_session):
    headers = register_and_auth(client, email="sync@example.com")

    # Upload endpoints are removed
    assert client.post("/api/excel/inspect", headers=headers).status_code == 404
    assert client.post("/api/excel/confirm", headers=headers).status_code == 404

    # Master timetable auto-synced on register (13 daily activities from 10:00 to 22:30)
    active = client.get("/api/timetable/active", headers=headers).json()
    assert active is not None
    assert active["version_number"] == 1
    assert active["source_filename"] == "master_timetable.xlsx"
    assert active["activity_count"] == 13

    # Subsequent sync when file hasn't changed does NOT create duplicate version or tasks
    sync2 = client.post("/api/timetable/sync", headers=headers).json()
    assert sync2["synced"] is False
    assert len(client.get("/api/timetable/versions", headers=headers).json()) == 1

    # Master Excel download works
    dl = client.get("/api/timetable/master/download", headers=headers)
    assert dl.status_code == 200
    assert len(dl.content) > 2000


def test_missed_tasks_leave_days_reschedule_and_manual_correction(client, db_session):
    headers = register_and_auth(client, email="leave@example.com")
    yesterday = date.today() - timedelta(days=1)
    two_days_ago = date.today() - timedelta(days=2)

    # Querying yesterday automatically detects uncompleted tasks as missed
    y_sched = client.get(f"/api/timetable/daily?target_date={yesterday.isoformat()}", headers=headers).json()
    assert y_sched["progress"]["missed_count"] == 13
    assert all(item["status"] == "missed" for item in y_sched["items"])
    assert y_sched["weekly_focus"] is not None

    # Manually correct one missed task to partially_completed
    first_act_id = y_sched["items"][0]["activity"]["id"]
    corr = client.post(
        f"/api/timetable/activities/{first_act_id}/status",
        headers=headers,
        json={
            "schedule_date": yesterday.isoformat(),
            "status": "partially_completed",
            "reason": "Did half of morning setup offline",
        },
    )
    assert corr.status_code == 200

    # Reschedule second missed task to tomorrow
    second_act_id = y_sched["items"][1]["activity"]["id"]
    tomorrow = date.today() + timedelta(days=1)
    resch = client.post(
        f"/api/timetable/activities/{second_act_id}/reschedule",
        headers=headers,
        json={
            "from_date": yesterday.isoformat(),
            "to_date": tomorrow.isoformat(),
            "new_start_time": "16:30",
            "new_end_time": "17:30",
            "reason": "Moved to tomorrow afternoon",
        },
    )
    assert resch.status_code == 201

    y_after = client.get(f"/api/timetable/daily?target_date={yesterday.isoformat()}", headers=headers).json()
    assert y_after["items"][0]["status"] == "partially_completed"
    assert y_after["items"][1]["status"] == "rescheduled"
    assert y_after["progress"]["missed_count"] == 11

    # Mark two_days_ago as Personal Leave -> tasks become leave_exempt (NOT missed, NOT productive)
    lv = client.put(
        "/api/leave",
        headers=headers,
        json={"leave_date": two_days_ago.isoformat(), "leave_type": "leave", "reason": "Doctor visit"},
    )
    assert lv.status_code == 200

    td_sched = client.get(f"/api/timetable/daily?target_date={two_days_ago.isoformat()}", headers=headers).json()
    assert td_sched["progress"]["is_leave_day"] is True
    assert td_sched["progress"]["leave_exempt_count"] == 13
    assert td_sched["progress"]["missed_count"] == 0
    assert td_sched["progress"]["effective_planned_minutes"] == 0
    assert all(i["status"] == "leave_exempt" for i in td_sched["items"])

    # Analytics reflects leave day, missed tasks, partially completed, and backup includes all records
    analytics = client.get(
        f"/api/analytics?start_date={two_days_ago.isoformat()}&end_date={yesterday.isoformat()}",
        headers=headers,
    ).json()
    assert analytics["summary"]["total_leave_days"] == 1
    assert analytics["summary"]["total_leave_exempt_tasks"] == 13
    assert analytics["summary"]["total_partially_completed_tasks"] == 1
    assert analytics["summary"]["total_missed_tasks"] == 11
    assert analytics["summary"]["total_productive_hours"] == 0.0

    # Backup JSON export contains leave records, statuses, and versions
    backup = client.get("/api/exports/backup", headers=headers)
    assert backup.status_code == 200
    b_data = backup.json()
    assert len(b_data["leave_records"]) == 1
    assert len(b_data["daily_activity_statuses"]) >= 12
    assert len(b_data["timetable_versions"]) == 1


def test_cron_reconcile_and_deployment_compatibility(client):
    headers = register_and_auth(client, email="cron@example.com")
    cron_resp = client.post("/api/cron/reconcile")
    assert cron_resp.status_code == 200
    assert cron_resp.json()["status"] == "ok"

    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["database_backend"] in ("sqlite", "postgresql")

    assert normalize_database_url("postgres://u:p@db.neon.tech/app") == "postgresql+psycopg://u:p@db.neon.tech/app"
    assert normalize_database_url("postgresql://u:p@db.neon.tech/app") == "postgresql+psycopg://u:p@db.neon.tech/app"

    # Cross-device session consistency: login again and observe same active session
    daily = client.get(f"/api/timetable/daily?target_date={date.today().isoformat()}", headers=headers).json()
    act_id = daily["items"][0]["activity"]["id"]
    s = client.post("/api/sessions/start", headers=headers, json={"activity_id": act_id}).json()

    login2 = client.post(
        "/api/auth/login",
        json={"email": "cron@example.com", "password": "StrongPassword123!"},
    ).json()
    headers2 = {"Authorization": f"Bearer {login2['access_token']}"}
    active_on_device2 = client.get("/api/sessions/active", headers=headers2).json()
    assert active_on_device2["id"] == s["id"]
    assert active_on_device2["status"] == "running"
