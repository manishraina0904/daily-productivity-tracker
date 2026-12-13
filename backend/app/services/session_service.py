from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import (
    Category,
    CompletionReport,
    DailyActivityStatus,
    ScheduledActivity,
    SessionEvent,
    TrackingSession,
    User,
)
from app.schemas import (
    CompletionReportCreate,
    CompletionReportResponse,
    CompletionReportUpdate,
    ManualSessionAdjustmentRequest,
    OfflineSyncBatchRequest,
    SessionActionRequest,
    SessionEventResponse,
    StartSessionRequest,
    SubmitReportResult,
    TrackingSessionResponse,
)
from app.services.audit_service import record_audit_log
from app.services.timetable_service import (
    compute_session_elapsed_seconds,
    get_daily_schedule,
    get_user_today,
    resolve_or_create_category,
    select_next_activity,
)


def _as_utc(ts: datetime | None) -> datetime:
    if ts is None:
        return datetime.now(timezone.utc)
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def serialize_session(db: Session, s: TrackingSession) -> TrackingSessionResponse:
    now_utc = datetime.now(timezone.utc)
    cat_color = "#6366f1"
    if s.category_id:
        cat = db.query(Category).filter(Category.id == s.category_id).first()
        if cat:
            cat_color = cat.color

    report_resp = None
    if s.completion_report is not None:
        report_resp = CompletionReportResponse.model_validate(s.completion_report)

    return TrackingSessionResponse(
        id=s.id,
        timetable_version_id=s.timetable_version_id,
        activity_id=s.activity_id,
        schedule_date=s.schedule_date,
        activity_title=s.activity_title,
        category_id=s.category_id,
        category_name=s.category_name,
        category_color=cat_color,
        planned_start_time=s.planned_start_time,
        planned_end_time=s.planned_end_time,
        planned_duration_minutes=s.planned_duration_minutes,
        is_unscheduled=s.is_unscheduled,
        is_break=s.is_break,
        started_at=_as_utc(s.started_at),
        last_resumed_at=_as_utc(s.last_resumed_at) if s.last_resumed_at else None,
        ended_at=_as_utc(s.ended_at) if s.ended_at else None,
        status=s.status,
        accumulated_active_seconds=s.accumulated_active_seconds,
        total_paused_seconds=s.total_paused_seconds,
        pause_count=s.pause_count,
        current_elapsed_seconds=compute_session_elapsed_seconds(s, now_utc),
        server_now=now_utc,
        events=[SessionEventResponse.model_validate(e) for e in s.events],
        completion_report=report_resp,
    )


def get_active_session(db: Session, user_id: int) -> TrackingSession | None:
    return (
        db.query(TrackingSession)
        .filter(
            TrackingSession.user_id == user_id,
            TrackingSession.status.in_(["running", "paused", "awaiting_report"]),
        )
        .order_by(TrackingSession.created_at.desc())
        .first()
    )


def _get_user_session(db: Session, user_id: int, session_id: int) -> TrackingSession:
    session = (
        db.query(TrackingSession)
        .filter(TrackingSession.id == session_id, TrackingSession.user_id == user_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracking session not found.")
    return session


def start_session(db: Session, user: User, payload: StartSessionRequest) -> TrackingSession:
    if payload.client_session_uuid:
        existing_uuid = (
            db.query(TrackingSession)
            .filter(
                TrackingSession.user_id == user.id,
                TrackingSession.client_session_uuid == payload.client_session_uuid,
            )
            .first()
        )
        if existing_uuid:
            return existing_uuid

    active = get_active_session(db, user.id)
    if active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Another session is already active ('{active.activity_title}', status: {active.status}). Stop or discard it before starting a new session.",
        )

    event_ts = _as_utc(payload.client_timestamp)
    schedule_date = payload.schedule_date or get_user_today(user)

    if payload.activity_id is not None:
        act = (
            db.query(ScheduledActivity)
            .filter(ScheduledActivity.id == payload.activity_id, ScheduledActivity.user_id == user.id)
            .first()
        )
        if not act:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduled activity not found.")
        cat = db.query(Category).filter(Category.id == act.category_id).first() if act.category_id else None
        is_break = cat.is_break if cat else False
        title = act.activity_name
        cat_id = act.category_id
        cat_name = cat.name if cat else act.category_name_snapshot
        p_start = act.start_time
        p_end = act.end_time
        p_dur = act.planned_duration_minutes
        tv_id = act.timetable_version_id
        is_unscheduled = False

        # Clear skipped override if user decides to start the skipped activity
        db.query(DailyActivityStatus).filter(
            DailyActivityStatus.user_id == user.id,
            DailyActivityStatus.activity_id == act.id,
            DailyActivityStatus.schedule_date == schedule_date,
        ).delete()
    else:
        title = (payload.activity_title or "").strip()
        if not title:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Activity title is required when starting an unscheduled session.",
            )
        cat = resolve_or_create_category(db, user.id, payload.category_name, payload.category_id)
        cat_id = cat.id
        cat_name = cat.name
        is_break = payload.is_break or cat.is_break
        p_start = None
        p_end = None
        p_dur = None
        tv_id = None
        is_unscheduled = True

    session = TrackingSession(
        user_id=user.id,
        timetable_version_id=tv_id,
        activity_id=payload.activity_id,
        schedule_date=schedule_date,
        activity_title=title,
        category_id=cat_id,
        category_name=cat_name,
        planned_start_time=p_start,
        planned_end_time=p_end,
        planned_duration_minutes=p_dur,
        is_unscheduled=is_unscheduled,
        is_break=is_break,
        started_at=event_ts,
        last_resumed_at=event_ts,
        ended_at=None,
        status="running",
        accumulated_active_seconds=0,
        total_paused_seconds=0,
        pause_count=0,
        client_session_uuid=payload.client_session_uuid,
    )
    db.add(session)
    db.flush()

    db.add(
        SessionEvent(
            session_id=session.id,
            event_type="start",
            event_timestamp=event_ts,
            notes="Started unscheduled task" if is_unscheduled else "Started scheduled activity",
        )
    )
    db.commit()
    db.refresh(session)
    return session


def pause_session(db: Session, user: User, session_id: int, payload: SessionActionRequest) -> TrackingSession:
    session = _get_user_session(db, user.id, session_id)
    if session.status != "running":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cannot pause session in status '{session.status}'.")

    event_ts = _as_utc(payload.client_timestamp)
    if session.last_resumed_at:
        delta = max(0, int((event_ts - _as_utc(session.last_resumed_at)).total_seconds()))
        session.accumulated_active_seconds += delta

    session.last_resumed_at = None
    session.pause_count += 1
    session.status = "paused"
    db.add(
        SessionEvent(
            session_id=session.id,
            event_type="pause",
            event_timestamp=event_ts,
            notes=payload.notes,
        )
    )
    db.commit()
    db.refresh(session)
    return session


def resume_session(db: Session, user: User, session_id: int, payload: SessionActionRequest) -> TrackingSession:
    session = _get_user_session(db, user.id, session_id)
    if session.status != "paused":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cannot resume session in status '{session.status}'.")

    event_ts = _as_utc(payload.client_timestamp)
    last_pause = (
        db.query(SessionEvent)
        .filter(SessionEvent.session_id == session.id, SessionEvent.event_type == "pause")
        .order_by(SessionEvent.event_timestamp.desc())
        .first()
    )
    if last_pause:
        pause_delta = max(0, int((event_ts - _as_utc(last_pause.event_timestamp)).total_seconds()))
        session.total_paused_seconds += pause_delta

    session.last_resumed_at = event_ts
    session.status = "running"
    db.add(
        SessionEvent(
            session_id=session.id,
            event_type="resume",
            event_timestamp=event_ts,
            notes=payload.notes,
        )
    )
    db.commit()
    db.refresh(session)
    return session


def stop_session(db: Session, user: User, session_id: int, payload: SessionActionRequest) -> TrackingSession:
    session = _get_user_session(db, user.id, session_id)
    if session.status not in ("running", "paused"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cannot stop session in status '{session.status}'.")

    event_ts = _as_utc(payload.client_timestamp)
    if session.status == "running" and session.last_resumed_at:
        delta = max(0, int((event_ts - _as_utc(session.last_resumed_at)).total_seconds()))
        session.accumulated_active_seconds += delta
    elif session.status == "paused":
        last_pause = (
            db.query(SessionEvent)
            .filter(SessionEvent.session_id == session.id, SessionEvent.event_type == "pause")
            .order_by(SessionEvent.event_timestamp.desc())
            .first()
        )
        if last_pause:
            pause_delta = max(0, int((event_ts - _as_utc(last_pause.event_timestamp)).total_seconds()))
            session.total_paused_seconds += pause_delta

    session.last_resumed_at = None
    session.ended_at = event_ts
    session.status = "awaiting_report"
    db.add(
        SessionEvent(
            session_id=session.id,
            event_type="stop",
            event_timestamp=event_ts,
            notes=payload.notes,
        )
    )
    db.commit()
    db.refresh(session)
    return session


def cancel_stop_session(db: Session, user: User, session_id: int, payload: SessionActionRequest) -> TrackingSession:
    session = _get_user_session(db, user.id, session_id)
    if session.status != "awaiting_report":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only a session awaiting completion report can be returned to active state (current: '{session.status}').",
        )

    event_ts = _as_utc(payload.client_timestamp)
    session.ended_at = None
    session.last_resumed_at = event_ts
    session.status = "running"
    db.add(
        SessionEvent(
            session_id=session.id,
            event_type="cancel_stop",
            event_timestamp=event_ts,
            notes=payload.notes or "Cancelled accidental stop and returned to session",
        )
    )
    db.commit()
    db.refresh(session)
    return session


def discard_session(db: Session, user: User, session_id: int, payload: SessionActionRequest) -> TrackingSession:
    session = _get_user_session(db, user.id, session_id)
    if session.status not in ("running", "paused", "awaiting_report"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cannot discard session in status '{session.status}'.")

    event_ts = _as_utc(payload.client_timestamp)
    old_status = session.status
    session.last_resumed_at = None
    session.ended_at = event_ts
    session.status = "discarded"
    db.add(
        SessionEvent(
            session_id=session.id,
            event_type="discard",
            event_timestamp=event_ts,
            notes=payload.notes,
        )
    )
    record_audit_log(
        db,
        user_id=user.id,
        entity_type="tracking_session",
        entity_id=session.id,
        action="discard",
        old_value={"status": old_status, "accumulated_active_seconds": session.accumulated_active_seconds},
        new_value={"status": "discarded"},
        reason=payload.notes,
    )
    db.commit()
    db.refresh(session)
    return session


def adjust_session_time(
    db: Session, user: User, session_id: int, payload: ManualSessionAdjustmentRequest
) -> TrackingSession:
    session = _get_user_session(db, user.id, session_id)
    if session.status == "running":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Pause or stop the session before applying a manual time adjustment.",
        )

    old_seconds = session.accumulated_active_seconds
    session.accumulated_active_seconds = payload.adjusted_active_seconds
    now_utc = datetime.now(timezone.utc)
    db.add(
        SessionEvent(
            session_id=session.id,
            event_type="manual_adjust",
            event_timestamp=now_utc,
            notes=f"Adjusted from {old_seconds}s to {payload.adjusted_active_seconds}s: {payload.reason}",
        )
    )
    record_audit_log(
        db,
        user_id=user.id,
        entity_type="tracking_session",
        entity_id=session.id,
        action="manual_time_correction",
        old_value={"accumulated_active_seconds": old_seconds},
        new_value={"accumulated_active_seconds": payload.adjusted_active_seconds},
        reason=payload.reason,
    )
    db.commit()
    db.refresh(session)
    return session


def submit_completion_report(
    db: Session, user: User, session_id: int, payload: CompletionReportCreate
) -> SubmitReportResult:
    session = _get_user_session(db, user.id, session_id)
    if session.status not in ("awaiting_report", "running", "paused"):
        if session.completion_report is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Completion report already submitted for this session.")

    if session.status in ("running", "paused"):
        session = stop_session(db, user, session_id, SessionActionRequest())

    now_utc = datetime.now(timezone.utc)
    report = CompletionReport(
        session_id=session.id,
        user_id=user.id,
        accomplished=payload.accomplished,
        specific_work=payload.specific_work,
        deliverables=payload.deliverables,
        problems=payload.problems,
        completion_status=payload.completion_status,
        remaining_work=payload.remaining_work,
        next_session_plan=payload.next_session_plan,
        productivity_rating=payload.productivity_rating,
        distractions=payload.distractions,
        additional_notes=payload.additional_notes,
        submitted_at=now_utc,
        updated_at=now_utc,
    )
    db.add(report)
    session.status = "completed"
    db.add(
        SessionEvent(
            session_id=session.id,
            event_type="complete",
            event_timestamp=now_utc,
            notes=f"Completion report submitted ({payload.completion_status}, rating {payload.productivity_rating}/5)",
        )
    )
    db.commit()
    db.refresh(session)
    db.refresh(report)

    schedule = get_daily_schedule(db, user, session.schedule_date, serialize_session)
    next_act = select_next_activity(schedule.items, after_activity_id=session.activity_id)
    return SubmitReportResult(
        session=serialize_session(db, session),
        report=CompletionReportResponse.model_validate(report),
        next_activity=next_act,
        all_tasks_finished_today=next_act is None,
    )


def update_completion_report(
    db: Session, user: User, report_id: int, payload: CompletionReportUpdate
) -> CompletionReport:
    report = (
        db.query(CompletionReport)
        .filter(CompletionReport.id == report_id, CompletionReport.user_id == user.id)
        .first()
    )
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Completion report not found.")

    old_val = {
        "accomplished": report.accomplished,
        "completion_status": report.completion_status,
        "productivity_rating": report.productivity_rating,
        "remaining_work": report.remaining_work,
    }
    for field in (
        "accomplished",
        "specific_work",
        "deliverables",
        "problems",
        "completion_status",
        "remaining_work",
        "next_session_plan",
        "productivity_rating",
        "distractions",
        "additional_notes",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(report, field, val)

    report.updated_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        user_id=user.id,
        entity_type="completion_report",
        entity_id=report.id,
        action="update",
        old_value=old_val,
        new_value={
            "accomplished": report.accomplished,
            "completion_status": report.completion_status,
            "productivity_rating": report.productivity_rating,
            "remaining_work": report.remaining_work,
        },
        reason=payload.edit_reason,
    )
    db.commit()
    db.refresh(report)
    return report


def sync_offline_events(db: Session, user: User, payload: OfflineSyncBatchRequest) -> dict:
    processed = 0
    errors: list[str] = []
    sorted_events = sorted(payload.events, key=lambda e: _as_utc(e.timestamp))

    for ev in sorted_events:
        try:
            if ev.action == "start":
                start_session(
                    db,
                    user,
                    StartSessionRequest(
                        activity_id=ev.activity_id,
                        schedule_date=ev.schedule_date,
                        activity_title=ev.activity_title,
                        category_id=ev.category_id,
                        is_break=ev.is_break,
                        client_session_uuid=ev.client_session_uuid,
                        client_timestamp=ev.timestamp,
                    ),
                )
                processed += 1
                continue

            session = (
                db.query(TrackingSession)
                .filter(
                    TrackingSession.user_id == user.id,
                    TrackingSession.client_session_uuid == ev.client_session_uuid,
                )
                .first()
            )
            if not session:
                errors.append(f"Session {ev.client_session_uuid} not found for '{ev.action}'.")
                continue

            req = SessionActionRequest(client_timestamp=ev.timestamp, notes=ev.notes)
            if ev.action == "pause" and session.status == "running":
                pause_session(db, user, session.id, req)
            elif ev.action == "resume" and session.status == "paused":
                resume_session(db, user, session.id, req)
            elif ev.action == "stop" and session.status in ("running", "paused"):
                stop_session(db, user, session.id, req)
            elif ev.action == "discard" and session.status in ("running", "paused", "awaiting_report"):
                discard_session(db, user, session.id, req)
            processed += 1
        except Exception as exc:
            errors.append(str(exc))

    active = get_active_session(db, user.id)
    return {
        "processed": processed,
        "errors": errors,
        "active_session": serialize_session(db, active) if active else None,
    }
