from datetime import date, datetime, timedelta, timezone

from tests.conftest import register_and_auth


def test_edge_cases_late_overtime_timetable_change_and_discard(client):
    headers = register_and_auth(client, email="edge@example.com")
    today = date(2026, 12, 13)

    # Create activity scheduled 09:00-10:00 (60m)
    act = client.post(
        "/api/timetable/activities",
        headers=headers,
        json={
            "day_of_week": "Daily",
            "activity_name": "System Architecture",
            "category_name": "AI/ML Project Development",
            "start_time": "09:00",
            "end_time": "10:00",
            "priority": "High",
            "recurrence_rule": "Daily",
            "effective_from": today.isoformat(),
        },
    ).json()

    # Start session
    t0 = datetime(2026, 12, 13, 10, 30, 0, tzinfo=timezone.utc)
    sess = client.post(
        "/api/sessions/start",
        headers=headers,
        json={
            "activity_id": act["id"],
            "schedule_date": today.isoformat(),
            "client_timestamp": t0.isoformat(),
        },
    ).json()

    # Change timetable activity title while session is active
    upd = client.patch(
        f"/api/timetable/activities/{act['id']}",
        headers=headers,
        json={"activity_name": "Renamed Architecture"},
    )
    assert upd.status_code == 200

    # Stop session beyond planned duration (75 minutes = 4500s > 60m planned)
    t1 = t0 + timedelta(minutes=75)
    stopped = client.post(
        f"/api/sessions/{sess['id']}/stop",
        headers=headers,
        json={"client_timestamp": t1.isoformat()},
    ).json()
    assert stopped["accumulated_active_seconds"] == 4500
    assert stopped["activity_title"] == "System Architecture"

    # Submit report
    rep = client.post(
        f"/api/reports/session/{sess['id']}",
        headers=headers,
        json={
            "accomplished": "Completed architecture doc",
            "completion_status": "Fully completed",
            "productivity_rating": 5,
            "distractions": "No distractions",
        },
    )
    assert rep.status_code == 201

    # Start and discard an accidental unscheduled session
    s2 = client.post(
        "/api/sessions/start",
        headers=headers,
        json={"activity_title": "Accidental Click", "schedule_date": today.isoformat()},
    ).json()
    disc = client.post(f"/api/sessions/{s2['id']}/discard", headers=headers, json={"notes": "Misclick"})
    assert disc.status_code == 200
    assert disc.json()["status"] == "discarded"

    # Discarded session is excluded from history
    hist = client.get("/api/sessions/history", headers=headers).json()
    assert len(hist) == 1
    assert hist[0]["activity_title"] == "System Architecture"
