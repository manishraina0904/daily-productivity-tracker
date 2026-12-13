from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import CompletionReport, TrackingSession, User
from app.schemas import (
    ManualSessionAdjustmentRequest,
    OfflineSyncBatchRequest,
    SessionActionRequest,
    StartSessionRequest,
    TrackingSessionResponse,
)
from app.services.session_service import (
    adjust_session_time,
    cancel_stop_session,
    discard_session,
    get_active_session,
    pause_session,
    resume_session,
    serialize_session,
    start_session,
    stop_session,
    sync_offline_events,
)

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("/active", response_model=TrackingSessionResponse | None)
def fetch_active_session(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    session = get_active_session(db, current_user.id)
    return serialize_session(db, session) if session else None


@router.post("/start", response_model=TrackingSessionResponse, status_code=status.HTTP_201_CREATED)
def start_tracking(
    payload: StartSessionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    session = start_session(db, current_user, payload)
    return serialize_session(db, session)


@router.post("/{session_id}/pause", response_model=TrackingSessionResponse)
def pause_tracking(
    session_id: int,
    payload: SessionActionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    session = pause_session(db, current_user, session_id, payload)
    return serialize_session(db, session)


@router.post("/{session_id}/resume", response_model=TrackingSessionResponse)
def resume_tracking(
    session_id: int,
    payload: SessionActionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    session = resume_session(db, current_user, session_id, payload)
    return serialize_session(db, session)


@router.post("/{session_id}/stop", response_model=TrackingSessionResponse)
def stop_tracking(
    session_id: int,
    payload: SessionActionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    session = stop_session(db, current_user, session_id, payload)
    return serialize_session(db, session)


@router.post("/{session_id}/cancel-stop", response_model=TrackingSessionResponse)
def cancel_stop_tracking(
    session_id: int,
    payload: SessionActionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    session = cancel_stop_session(db, current_user, session_id, payload)
    return serialize_session(db, session)


@router.post("/{session_id}/discard", response_model=TrackingSessionResponse)
def discard_tracking(
    session_id: int,
    payload: SessionActionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    session = discard_session(db, current_user, session_id, payload)
    return serialize_session(db, session)


@router.post("/{session_id}/adjust", response_model=TrackingSessionResponse)
def adjust_tracking_time(
    session_id: int,
    payload: ManualSessionAdjustmentRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    session = adjust_session_time(db, current_user, session_id, payload)
    return serialize_session(db, session)


@router.post("/sync")
def sync_offline(
    payload: OfflineSyncBatchRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    return sync_offline_events(db, current_user, payload)


@router.get("/history", response_model=list[TrackingSessionResponse])
def list_session_history(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    completion_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    q = db.query(TrackingSession).filter(
        TrackingSession.user_id == current_user.id,
        TrackingSession.status != "discarded",
    )
    if start_date:
        q = q.filter(TrackingSession.schedule_date >= start_date)
    if end_date:
        q = q.filter(TrackingSession.schedule_date <= end_date)
    if category_id is not None:
        q = q.filter(TrackingSession.category_id == category_id)
    if status_filter:
        q = q.filter(TrackingSession.status == status_filter)
    if completion_status:
        q = q.join(CompletionReport).filter(CompletionReport.completion_status == completion_status)
    if search:
        pattern = f"%{search.strip()}%"
        q = q.outerjoin(CompletionReport).filter(
            or_(
                TrackingSession.activity_title.ilike(pattern),
                TrackingSession.category_name.ilike(pattern),
                CompletionReport.accomplished.ilike(pattern),
                CompletionReport.deliverables.ilike(pattern),
                CompletionReport.problems.ilike(pattern),
            )
        )

    rows = q.order_by(TrackingSession.schedule_date.desc(), TrackingSession.started_at.desc()).limit(limit).all()
    return [serialize_session(db, r) for r in rows]
