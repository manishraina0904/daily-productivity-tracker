from datetime import date

from app.models import ScheduledActivity
from tests.conftest import register_and_auth


def test_completion_report_next_task_workflow_and_audit(client, db_session):
    headers = register_and_auth(client, email="workflow@example.com")
    # Clear auto-synced master activities so this unit test isolates its 2 sequential tasks
    db_session.query(ScheduledActivity).update({"is_archived": True})
    db_session.commit()
    today = date(2026, 12, 13)

    a1 = client.post(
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
    a2 = client.post(
        "/api/timetable/activities",
        headers=headers,
        json={
            "day_of_week": "Daily",
            "activity_name": "Claude Learning",
            "category_name": "Claude Courses & Certification",
            "start_time": "16:00",
            "end_time": "18:00",
            "priority": "High",
            "recurrence_rule": "Daily",
            "effective_from": today.isoformat(),
        },
    ).json()

    s1 = client.post("/api/sessions/start", headers=headers, json={"activity_id": a1["id"], "schedule_date": today.isoformat()}).json()
    client.post(f"/api/sessions/{s1['id']}/stop", headers=headers, json={})

    submit = client.post(
        f"/api/reports/session/{s1['id']}",
        headers=headers,
        json={
            "accomplished": "Implemented stopwatch backend",
            "specific_work": "FastAPI endpoints",
            "deliverables": "session_service.py",
            "problems": "None",
            "completion_status": "Fully completed",
            "remaining_work": "Frontend UI",
            "next_session_plan": "Start Claude course",
            "productivity_rating": 5,
            "distractions": "No distractions",
            "additional_notes": "Solid flow",
        },
    )
    assert submit.status_code == 201, submit.text
    res = submit.json()
    assert res["session"]["status"] == "completed"
    assert res["next_activity"]["activity"]["id"] == a2["id"]
    assert res["next_activity"]["activity"]["activity_name"] == "Claude Learning"
    assert res["all_tasks_finished_today"] is False

    # Edit report and inspect audit log
    rep_id = res["report"]["id"]
    edit = client.patch(
        f"/api/reports/{rep_id}",
        headers=headers,
        json={"accomplished": "Implemented stopwatch + tests", "edit_reason": "Added test info"},
    )
    assert edit.status_code == 200
    audit = client.get(f"/api/reports/{rep_id}/audit", headers=headers).json()
    assert len(audit) == 1
    assert audit[0]["reason"] == "Added test info"

    # Complete second task -> all_tasks_finished_today True
    s2 = client.post("/api/sessions/start", headers=headers, json={"activity_id": a2["id"], "schedule_date": today.isoformat()}).json()
    client.post(f"/api/sessions/{s2['id']}/stop", headers=headers, json={})
    submit2 = client.post(
        f"/api/reports/session/{s2['id']}",
        headers=headers,
        json={
            "accomplished": "Completed Lesson 4",
            "completion_status": "Fully completed",
            "productivity_rating": 4,
            "distractions": "No distractions",
        },
    ).json()
    assert submit2["next_activity"] is None
    assert submit2["all_tasks_finished_today"] is True
