from datetime import date, datetime, timedelta, timezone

from app.models import ScheduledActivity
from tests.conftest import register_and_auth


def test_analytics_daily_review_and_exports(client, db_session):
    headers = register_and_auth(client, email="analytics@example.com")
    # Clear auto-synced master activities so this unit test isolates its 2 tasks (3.0h planned)
    db_session.query(ScheduledActivity).update({"is_archived": True})
    db_session.commit()
    today = date(2026, 12, 13)

    work_act = client.post(
        "/api/timetable/activities",
        headers=headers,
        json={
            "day_of_week": "Daily",
            "activity_name": "Python & DSA",
            "category_name": "Python & DSA Practice",
            "start_time": "10:00",
            "end_time": "12:00",
            "priority": "High",
            "recurrence_rule": "Daily",
            "effective_from": today.isoformat(),
        },
    ).json()
    break_act = client.post(
        "/api/timetable/activities",
        headers=headers,
        json={
            "day_of_week": "Daily",
            "activity_name": "Lunch",
            "category_name": "Meals",
            "start_time": "12:00",
            "end_time": "13:00",
            "priority": "Low",
            "recurrence_rule": "Daily",
            "effective_from": today.isoformat(),
        },
    ).json()

    t0 = datetime(2026, 12, 13, 4, 30, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(minutes=60)
    t2 = t1 + timedelta(minutes=15)
    t3 = t2 + timedelta(minutes=30)

    s1 = client.post(
        "/api/sessions/start",
        headers=headers,
        json={"activity_id": work_act["id"], "schedule_date": today.isoformat(), "client_timestamp": t0.isoformat()},
    ).json()
    client.post(f"/api/sessions/{s1['id']}/pause", headers=headers, json={"client_timestamp": t1.isoformat()})
    client.post(f"/api/sessions/{s1['id']}/resume", headers=headers, json={"client_timestamp": t2.isoformat()})
    client.post(f"/api/sessions/{s1['id']}/stop", headers=headers, json={"client_timestamp": t3.isoformat()})
    client.post(
        f"/api/reports/session/{s1['id']}",
        headers=headers,
        json={
            "accomplished": "Solved 3 DP problems",
            "deliverables": "solutions.py",
            "completion_status": "Partially completed",
            "remaining_work": "1 more graph problem",
            "productivity_rating": 4,
            "distractions": "No distractions",
        },
    )

    analytics = client.get(f"/api/analytics?start_date={today.isoformat()}&end_date={today.isoformat()}", headers=headers)
    assert analytics.status_code == 200
    data = analytics.json()
    summary = data["summary"]
    # 180 min total planned = 3.0h (120m productive + 60m break); 90m active = 1.5h; 15m paused = 0.25h
    assert summary["total_planned_hours"] == 3.0
    assert summary["effective_planned_hours"] == 2.0
    assert summary["total_tracked_active_hours"] == 1.5
    assert summary["total_productive_hours"] == 1.5
    assert summary["total_paused_hours"] == 0.25
    assert summary["total_untracked_scheduled_hours"] == 0.5
    assert summary["total_partially_completed_tasks"] == 1
    assert summary["total_completed_tasks"] == 0
    assert summary["productivity_percentage"] == 75.0
    assert summary["total_incomplete_tasks"] == 2

    # Factual daily review does not claim untracked Lunch was completed
    rev = client.get(f"/api/reviews/{today.isoformat()}", headers=headers).json()
    factual = rev["structured_summary"]
    assert len(factual["completed_work"]) == 1
    assert factual["completed_work"][0]["activity"] == "Python & DSA"
    assert len(factual["incomplete_work"]) == 1
    assert factual["incomplete_work"][0]["activity"] == "Lunch"

    save_rev = client.put(
        "/api/reviews",
        headers=headers,
        json={
            "review_date": today.isoformat(),
            "achievements": "Solved 3 DP problems",
            "job_applications_count": 4,
            "hr_emails_count": 5,
            "tomorrow_priorities": "Finish graph problem",
        },
    )
    assert save_rev.status_code == 200
    assert save_rev.json()["job_applications_count"] == 4

    # Exports
    xlsx = client.get(f"/api/exports/excel?start_date={today.isoformat()}&end_date={today.isoformat()}", headers=headers)
    assert xlsx.status_code == 200
    assert len(xlsx.content) > 2000

    csv_resp = client.get(f"/api/exports/csv?start_date={today.isoformat()}&end_date={today.isoformat()}", headers=headers)
    assert csv_resp.status_code == 200
    assert "Python & DSA" in csv_resp.text
