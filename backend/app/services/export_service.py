from __future__ import annotations

import csv
import io
import json
from datetime import date, datetime, timezone

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    Category,
    CompletionReport,
    DailyActivityStatus,
    DailyReview,
    LeaveRecord,
    ScheduledActivity,
    SessionEvent,
    TimetableVersion,
    TrackingSession,
    User,
)
from app.services.analytics_service import compute_analytics
from app.services.timetable_service import compute_session_elapsed_seconds, get_latest_version


def _style_header(ws, col_count: int) -> None:
    fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    font = Font(color="F8FAFC", bold=True)
    for idx in range(1, col_count + 1):
        cell = ws.cell(row=1, column=idx)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center")


def export_workbook_bytes(db: Session, user: User, start_date: date, end_date: date) -> bytes:
    wb = openpyxl.Workbook()

    # Sheet 1: Timetable
    ws1 = wb.active
    ws1.title = "Timetable"
    ws1_headers = [
        "Sheet",
        "Date",
        "Day",
        "Start Time",
        "End Time",
        "Activity",
        "Category",
        "Description",
        "Priority",
        "Expected Output",
        "Duration (min)",
        "Recurring",
        "Notes",
    ]
    ws1.append(ws1_headers)
    _style_header(ws1, len(ws1_headers))

    latest_ver = get_latest_version(db, user.id)
    if latest_ver:
        acts = (
            db.query(ScheduledActivity)
            .filter(
                ScheduledActivity.timetable_version_id == latest_ver.id,
                ScheduledActivity.is_archived.is_(False),
            )
            .order_by(ScheduledActivity.schedule_date, ScheduledActivity.day_of_week, ScheduledActivity.start_time)
            .all()
        )
        for a in acts:
            ws1.append([
                a.sheet_name or "Timetable",
                a.schedule_date.isoformat() if a.schedule_date else "",
                a.day_of_week,
                a.start_time,
                a.end_time,
                a.activity_name,
                a.category_name_snapshot,
                a.description or "",
                a.priority,
                a.expected_output or "",
                a.planned_duration_minutes,
                a.recurrence_rule,
                a.notes or "",
            ])

    # Sheet 2: Actual Time Sessions
    ws2 = wb.create_sheet("Actual Time Sessions")
    ws2_headers = [
        "Session ID",
        "Date",
        "Activity",
        "Category",
        "Unscheduled",
        "Status",
        "Planned Start",
        "Planned End",
        "Planned (min)",
        "Started At (UTC)",
        "Ended At (UTC)",
        "Active Duration (min)",
        "Paused Duration (min)",
        "Pause Count",
    ]
    ws2.append(ws2_headers)
    _style_header(ws2, len(ws2_headers))

    sessions = (
        db.query(TrackingSession)
        .filter(
            TrackingSession.user_id == user.id,
            TrackingSession.schedule_date >= start_date,
            TrackingSession.schedule_date <= end_date,
            TrackingSession.status != "discarded",
        )
        .order_by(TrackingSession.schedule_date.desc(), TrackingSession.started_at.desc())
        .all()
    )
    now_utc = datetime.now(timezone.utc)
    for s in sessions:
        active_min = round(compute_session_elapsed_seconds(s, now_utc) / 60.0, 1)
        paused_min = round(s.total_paused_seconds / 60.0, 1)
        ws2.append([
            s.id,
            s.schedule_date.isoformat(),
            s.activity_title,
            s.category_name,
            "Yes" if s.is_unscheduled else "No",
            s.status,
            s.planned_start_time or "",
            s.planned_end_time or "",
            s.planned_duration_minutes or 0,
            s.started_at.isoformat(),
            s.ended_at.isoformat() if s.ended_at else "",
            active_min,
            paused_min,
            s.pause_count,
        ])

    # Sheet 3: Task Completion Reports
    ws3 = wb.create_sheet("Task Completion Reports")
    ws3_headers = [
        "Session ID",
        "Date",
        "Activity",
        "Category",
        "Completion Status",
        "Rating (1-5)",
        "Accomplished",
        "Specific Work",
        "Deliverables",
        "Problems",
        "Remaining Work",
        "Next Session Plan",
        "Distractions",
        "Notes",
    ]
    ws3.append(ws3_headers)
    _style_header(ws3, len(ws3_headers))

    for s in sessions:
        rep = s.completion_report
        if not rep:
            continue
        ws3.append([
            s.id,
            s.schedule_date.isoformat(),
            s.activity_title,
            s.category_name,
            rep.completion_status,
            rep.productivity_rating,
            rep.accomplished,
            rep.specific_work or "",
            rep.deliverables or "",
            rep.problems or "",
            rep.remaining_work or "",
            rep.next_session_plan or "",
            rep.distractions,
            rep.additional_notes or "",
        ])

    analytics = compute_analytics(db, user, start_date=start_date, end_date=end_date)

    # Sheet 4: Daily Summary
    ws4 = wb.create_sheet("Daily Summary")
    ws4_headers = [
        "Date",
        "Day",
        "Leave / Holiday",
        "Planned Hours",
        "Effective Planned Hours",
        "Tracked Active Hours",
        "Productive Hours",
        "Break Hours",
        "Paused Hours",
        "Completed Tasks",
        "Partially Completed",
        "Missed Tasks",
        "Leave Exempt",
        "Task Completion Rate (%)",
    ]
    ws4.append(ws4_headers)
    _style_header(ws4, len(ws4_headers))
    for d in analytics["daily_series"]:
        ws4.append([
            d["date"],
            d["weekday"],
            d["leave_type"] or "Working Day",
            d["planned_hours"],
            d["effective_planned_hours"],
            d["tracked_active_hours"],
            d["productive_hours"],
            d["break_hours"],
            d["paused_hours"],
            d["completed_tasks"],
            d["partially_completed_tasks"],
            d["missed_tasks"],
            d["leave_exempt_tasks"],
            d["completion_rate"],
        ])

    # Sheet 5: Weekly Analytics
    ws5 = wb.create_sheet("Weekly Analytics")
    ws5_headers = [
        "ISO Week",
        "Planned Hours",
        "Effective Planned Hours",
        "Tracked Active Hours",
        "Productive Hours",
        "Paused Hours",
        "Scheduled Tasks",
        "Completed Tasks",
        "Partially Completed",
        "Missed Tasks",
        "Leave Days",
    ]
    ws5.append(ws5_headers)
    _style_header(ws5, len(ws5_headers))
    for w in analytics["weekly_series"]:
        ws5.append([
            w["week"],
            w["planned_hours"],
            w["effective_planned_hours"],
            w["tracked_active_hours"],
            w["productive_hours"],
            w["paused_hours"],
            w["scheduled_tasks"],
            w["completed_tasks"],
            w["partially_completed_tasks"],
            w["missed_tasks"],
            w["leave_days"],
        ])

    # Sheet 6: Leave & Holiday History
    ws6 = wb.create_sheet("Leave & Holidays")
    ws6_headers = ["Date", "Type", "Reason", "Recorded At"]
    ws6.append(ws6_headers)
    _style_header(ws6, len(ws6_headers))
    leaves = (
        db.query(LeaveRecord)
        .filter(
            LeaveRecord.user_id == user.id,
            LeaveRecord.leave_date >= start_date,
            LeaveRecord.leave_date <= end_date,
        )
        .order_by(LeaveRecord.leave_date.desc())
        .all()
    )
    for lv in leaves:
        ws6.append([lv.leave_date.isoformat(), lv.leave_type, lv.reason or "", lv.created_at.isoformat()])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


def export_sessions_csv(db: Session, user: User, start_date: date, end_date: date) -> str:
    sessions = (
        db.query(TrackingSession)
        .filter(
            TrackingSession.user_id == user.id,
            TrackingSession.schedule_date >= start_date,
            TrackingSession.schedule_date <= end_date,
            TrackingSession.status != "discarded",
        )
        .order_by(TrackingSession.schedule_date.desc(), TrackingSession.started_at.desc())
        .all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Session ID",
        "Date",
        "Activity",
        "Category",
        "Status",
        "Planned Minutes",
        "Active Minutes",
        "Paused Minutes",
        "Pause Count",
        "Completion Status",
        "Productivity Rating",
        "Accomplished",
        "Deliverables",
        "Problems",
        "Remaining Work",
    ])
    now_utc = datetime.now(timezone.utc)
    for s in sessions:
        rep = s.completion_report
        writer.writerow([
            s.id,
            s.schedule_date.isoformat(),
            s.activity_title,
            s.category_name,
            s.status,
            s.planned_duration_minutes or 0,
            round(compute_session_elapsed_seconds(s, now_utc) / 60.0, 1),
            round(s.total_paused_seconds / 60.0, 1),
            s.pause_count,
            rep.completion_status if rep else "",
            rep.productivity_rating if rep else "",
            rep.accomplished if rep else "",
            rep.deliverables if rep else "",
            rep.problems if rep else "",
            rep.remaining_work if rep else "",
        ])
    return buf.getvalue()


def export_full_json_backup(db: Session, user: User) -> str:
    """Create a complete JSON database backup of all persisted records for the user."""
    categories = db.query(Category).filter(Category.user_id == user.id).all()
    versions = db.query(TimetableVersion).filter(TimetableVersion.user_id == user.id).all()
    activities = db.query(ScheduledActivity).filter(ScheduledActivity.user_id == user.id).all()
    statuses = db.query(DailyActivityStatus).filter(DailyActivityStatus.user_id == user.id).all()
    leaves = db.query(LeaveRecord).filter(LeaveRecord.user_id == user.id).all()
    sessions = db.query(TrackingSession).filter(TrackingSession.user_id == user.id).all()
    session_ids = [s.id for s in sessions]
    events = db.query(SessionEvent).filter(SessionEvent.session_id.in_(session_ids)).all() if session_ids else []
    reports = db.query(CompletionReport).filter(CompletionReport.user_id == user.id).all()
    reviews = db.query(DailyReview).filter(DailyReview.user_id == user.id).all()
    audits = db.query(AuditLog).filter(AuditLog.user_id == user.id).all()

    payload = {
        "backup_generated_at": datetime.now(timezone.utc).isoformat(),
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "timezone": user.timezone,
        },
        "categories": [
            {"id": c.id, "name": c.name, "color": c.color, "is_break": c.is_break}
            for c in categories
        ],
        "timetable_versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "timetable_name": v.timetable_name,
                "source_filename": v.source_filename,
                "file_hash": v.file_hash,
                "effective_from": v.effective_from.isoformat(),
                "is_active": v.is_active,
                "uploaded_at": v.uploaded_at.isoformat(),
            }
            for v in versions
        ],
        "scheduled_activities": [
            {
                "id": a.id,
                "timetable_version_id": a.timetable_version_id,
                "sheet_name": a.sheet_name,
                "schedule_date": a.schedule_date.isoformat() if a.schedule_date else None,
                "day_of_week": a.day_of_week,
                "activity_name": a.activity_name,
                "category": a.category_name_snapshot,
                "start_time": a.start_time,
                "end_time": a.end_time,
                "planned_duration_minutes": a.planned_duration_minutes,
                "priority": a.priority,
                "recurrence_rule": a.recurrence_rule,
            }
            for a in activities
        ],
        "daily_activity_statuses": [
            {
                "id": st.id,
                "schedule_date": st.schedule_date.isoformat(),
                "activity_id": st.activity_id,
                "activity_name": st.activity_name_snapshot,
                "status": st.status,
                "auto_detected": st.auto_detected,
                "reason": st.reason,
            }
            for st in statuses
        ],
        "leave_records": [
            {
                "id": lv.id,
                "leave_date": lv.leave_date.isoformat(),
                "leave_type": lv.leave_type,
                "reason": lv.reason,
            }
            for lv in leaves
        ],
        "tracking_sessions": [
            {
                "id": s.id,
                "timetable_version_id": s.timetable_version_id,
                "activity_id": s.activity_id,
                "schedule_date": s.schedule_date.isoformat(),
                "activity_title": s.activity_title,
                "category_name": s.category_name,
                "status": s.status,
                "started_at": s.started_at.isoformat(),
                "ended_at": s.ended_at.isoformat() if s.ended_at else None,
                "accumulated_active_seconds": s.accumulated_active_seconds,
                "total_paused_seconds": s.total_paused_seconds,
                "pause_count": s.pause_count,
            }
            for s in sessions
        ],
        "session_events": [
            {
                "id": e.id,
                "session_id": e.session_id,
                "event_type": e.event_type,
                "event_timestamp": e.event_timestamp.isoformat(),
                "notes": e.notes,
            }
            for e in events
        ],
        "completion_reports": [
            {
                "id": r.id,
                "session_id": r.session_id,
                "accomplished": r.accomplished,
                "deliverables": r.deliverables,
                "problems": r.problems,
                "completion_status": r.completion_status,
                "remaining_work": r.remaining_work,
                "productivity_rating": r.productivity_rating,
                "distractions": r.distractions,
                "submitted_at": r.submitted_at.isoformat(),
            }
            for r in reports
        ],
        "daily_reviews": [
            {
                "id": dr.id,
                "review_date": dr.review_date.isoformat(),
                "achievements": dr.achievements,
                "missed_tasks": dr.missed_tasks,
                "lessons": dr.lessons,
                "job_applications_count": dr.job_applications_count,
                "hr_emails_count": dr.hr_emails_count,
                "tomorrow_priorities": dr.tomorrow_priorities,
            }
            for dr in reviews
        ],
        "audit_logs": [
            {
                "id": al.id,
                "entity_type": al.entity_type,
                "entity_id": al.entity_id,
                "action": al.action,
                "old_value": al.old_value,
                "new_value": al.new_value,
                "reason": al.reason,
                "created_at": al.created_at.isoformat(),
            }
            for al in audits
        ],
    }
    return json.dumps(payload, indent=2, default=str)
