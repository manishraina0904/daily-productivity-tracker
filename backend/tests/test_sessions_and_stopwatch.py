from datetime import date, datetime, timedelta, timezone

from tests.conftest import register_and_auth


def test_stopwatch_pause_resume_cancel_stop_and_multi_device_guard(client):
    headers = register_and_auth(client, email="timer@example.com")
    today = date(2026, 12, 13)

    # Create a scheduled activity
    act = client.post(
        "/api/timetable/activities",
        headers=headers,
        json={
            "day_of_week": "Daily",
            "activity_name": "AI Project Development",
            "category_name": "AI/ML Project Development",
            "start_time": "14:00",
            "end_time": "16:00",
            "priority": "High",
            "recurrence_rule": "Daily",
            "effective_from": today.isoformat(),
        },
    ).json()

    t0 = datetime(2026, 12, 13, 8, 30, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(minutes=15)  # 900s active
    t2 = t1 + timedelta(minutes=5)   # 300s paused
    t3 = t2 + timedelta(minutes=10)  # +600s active = 1500s

    # Start session
    s_resp = client.post(
        "/api/sessions/start",
        headers=headers,
        json={
            "activity_id": act["id"],
            "schedule_date": today.isoformat(),
            "client_timestamp": t0.isoformat(),
            "client_session_uuid": "device-a-uuid-1",
        },
    )
    assert s_resp.status_code == 201
    sid = s_resp.json()["id"]

    # Prevent duplicate active session from second device
    dup_resp = client.post(
        "/api/sessions/start",
        headers=headers,
        json={
            "activity_title": "Unscheduled Task",
            "schedule_date": today.isoformat(),
            "client_timestamp": t1.isoformat(),
            "client_session_uuid": "device-b-uuid-2",
        },
    )
    assert dup_resp.status_code == 409

    # Pause
    p_resp = client.post(f"/api/sessions/{sid}/pause", headers=headers, json={"client_timestamp": t1.isoformat()})
    assert p_resp.status_code == 200
    assert p_resp.json()["status"] == "paused"
    assert p_resp.json()["accumulated_active_seconds"] == 900
    assert p_resp.json()["pause_count"] == 1

    # Resume
    r_resp = client.post(f"/api/sessions/{sid}/resume", headers=headers, json={"client_timestamp": t2.isoformat()})
    assert r_resp.status_code == 200
    assert r_resp.json()["status"] == "running"
    assert r_resp.json()["total_paused_seconds"] == 300

    # Stop
    stop_resp = client.post(f"/api/sessions/{sid}/stop", headers=headers, json={"client_timestamp": t3.isoformat()})
    assert stop_resp.status_code == 200
    assert stop_resp.json()["status"] == "awaiting_report"
    assert stop_resp.json()["accumulated_active_seconds"] == 1500

    # Accidental stop -> Cancel and Return to Session
    cancel_resp = client.post(
        f"/api/sessions/{sid}/cancel-stop",
        headers=headers,
        json={"client_timestamp": (t3 + timedelta(seconds=10)).isoformat()},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "running"

    # Re-stop after another 60s
    t4 = t3 + timedelta(seconds=70)
    final_stop = client.post(f"/api/sessions/{sid}/stop", headers=headers, json={"client_timestamp": t4.isoformat()})
    assert final_stop.status_code == 200
    assert final_stop.json()["accumulated_active_seconds"] == 1560

    # Manual time correction with audit log
    adj = client.post(
        f"/api/sessions/{sid}/adjust",
        headers=headers,
        json={"adjusted_active_seconds": 1800, "reason": "Forgot to unpause for 4 minutes"},
    )
    assert adj.status_code == 200
    assert adj.json()["accumulated_active_seconds"] == 1800

    logs = client.get("/api/analytics/audit-logs", headers=headers).json()
    assert any(l["action"] == "manual_time_correction" for l in logs)


def test_offline_sync_and_unscheduled_session(client):
    headers = register_and_auth(client, email="offline@example.com")
    t0 = datetime(2026, 12, 13, 10, 0, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(minutes=20)

    sync = client.post(
        "/api/sessions/sync",
        headers=headers,
        json={
            "events": [
                {
                    "action": "start",
                    "client_session_uuid": "offline-1",
                    "timestamp": t0.isoformat(),
                    "schedule_date": "2026-12-13",
                    "activity_title": "Ad-hoc Bugfix",
                    "is_break": False,
                },
                {
                    "action": "stop",
                    "client_session_uuid": "offline-1",
                    "timestamp": t1.isoformat(),
                },
            ]
        },
    )
    assert sync.status_code == 200
    data = sync.json()
    assert data["processed"] == 2
    assert data["errors"] == []
    assert data["active_session"]["status"] == "awaiting_report"
    assert data["active_session"]["accumulated_active_seconds"] == 1200
    assert data["active_session"]["is_unscheduled"] is True
