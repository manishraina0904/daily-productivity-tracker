from datetime import date, timedelta
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse, Response
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import get_settings
from app.database import get_db
from app.models import (
    Category,
    DailyActivityStatus,
    ScheduledActivity,
    TimetableVersion,
    User,
)
from app.schemas import (
    DailyScheduleResponse,
    ManualActivityStatusRequest,
    MasterSyncResultResponse,
    RescheduleActivityRequest,
    ScheduledActivityCreate,
    ScheduledActivityResponse,
    ScheduledActivityUpdate,
    TimetableVersionResponse,
    YearCalendarResponse,
)
from app.services.session_service import serialize_session
from app.services.timetable_service import (
    _version_to_response,
    activity_to_response,
    archive_scheduled_activity,
    create_scheduled_activity,
    get_active_version,
    get_daily_schedule,
    get_latest_version,
    get_month_schedule,
    get_user_today,
    get_year_calendar,
    reschedule_activity,
    restore_timetable_version,
    set_manual_activity_status,
    sync_master_timetable,
    update_scheduled_activity,
)

settings = get_settings()
router = APIRouter(prefix="/timetable", tags=["timetable"])


@router.get("/active", response_model=TimetableVersionResponse | None)
def fetch_active_version(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    sync_master_timetable(db, current_user)
    ver = get_active_version(db, current_user.id)
    return _version_to_response(db, ver) if ver else None


@router.post("/sync", response_model=MasterSyncResultResponse)
def sync_master_excel(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    force: bool = Query(default=False),
):
    try:
        return sync_master_timetable(db, current_user, force=force)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/master/download")
def download_master_excel(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    ver = get_active_version(db, current_user.id)
    if ver and ver.stored_file_bytes:
        return Response(
            content=ver.stored_file_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{ver.source_filename}"'},
        )
    p = Path(settings.master_timetable_path)
    if p.exists():
        return FileResponse(
            path=str(p),
            filename=p.name,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Master Excel file not found.")


@router.get("/versions", response_model=list[TimetableVersionResponse])
def list_versions(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    versions = (
        db.query(TimetableVersion)
        .filter(TimetableVersion.user_id == current_user.id)
        .order_by(desc(TimetableVersion.version_number))
        .all()
    )
    return [_version_to_response(db, v) for v in versions]


@router.get("/versions/{version_id}/download")
def download_version_excel(
    version_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    ver = (
        db.query(TimetableVersion)
        .filter(TimetableVersion.id == version_id, TimetableVersion.user_id == current_user.id)
        .first()
    )
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timetable version not found.")
    if ver.stored_file_bytes:
        return Response(
            content=ver.stored_file_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{ver.source_filename}"'},
        )
    if ver.stored_file_path and Path(ver.stored_file_path).exists():
        return FileResponse(
            path=ver.stored_file_path,
            filename=ver.source_filename,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original Excel file is not stored for this version.")


@router.post("/versions/{version_id}/activate", response_model=TimetableVersionResponse)
def activate_version(
    version_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    try:
        return restore_timetable_version(db, current_user, version_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/daily", response_model=DailyScheduleResponse)
def get_daily(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    target_date: date | None = Query(default=None),
):
    dt = target_date or get_user_today(current_user)
    return get_daily_schedule(db, current_user, dt, serialize_session)


@router.get("/week", response_model=list[DailyScheduleResponse])
def get_week(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    start_date: date | None = Query(default=None),
):
    today = get_user_today(current_user)
    base = start_date or (today - timedelta(days=today.weekday()))
    return [get_daily_schedule(db, current_user, base + timedelta(days=i), serialize_session) for i in range(7)]


@router.get("/month", response_model=list[DailyScheduleResponse])
def get_month(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    year: int | None = Query(default=None, ge=1990, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
):
    today = get_user_today(current_user)
    return get_month_schedule(db, current_user, year or today.year, month or today.month, serialize_session)


@router.get("/year", response_model=YearCalendarResponse)
def get_year(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    year: int | None = Query(default=None, ge=1990, le=2100),
):
    today = get_user_today(current_user)
    return get_year_calendar(db, current_user, year or today.year)


@router.get("/activities", response_model=list[ScheduledActivityResponse])
def list_version_activities(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    version_id: int | None = Query(default=None),
):
    sync_master_timetable(db, current_user)
    if version_id is not None:
        ver = (
            db.query(TimetableVersion)
            .filter(TimetableVersion.id == version_id, TimetableVersion.user_id == current_user.id)
            .first()
        )
    else:
        ver = get_active_version(db, current_user.id) or get_latest_version(db, current_user.id)
    if not ver:
        return []

    categories = {c.id: c for c in db.query(Category).filter(Category.user_id == current_user.id).all()}
    acts = (
        db.query(ScheduledActivity)
        .filter(
            ScheduledActivity.timetable_version_id == ver.id,
            ScheduledActivity.user_id == current_user.id,
            ScheduledActivity.is_archived.is_(False),
        )
        .order_by(ScheduledActivity.schedule_date, ScheduledActivity.day_of_week, ScheduledActivity.start_time)
        .all()
    )
    return [activity_to_response(a, categories) for a in acts]


@router.post("/activities", response_model=ScheduledActivityResponse, status_code=status.HTTP_201_CREATED)
def add_activity(
    payload: ScheduledActivityCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    try:
        return create_scheduled_activity(db, current_user, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.patch("/activities/{activity_id}", response_model=ScheduledActivityResponse)
def edit_activity(
    activity_id: int,
    payload: ScheduledActivityUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    try:
        return update_scheduled_activity(db, current_user, activity_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/activities/{activity_id}/duplicate", response_model=ScheduledActivityResponse, status_code=status.HTTP_201_CREATED)
def duplicate_activity(
    activity_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    target_day: str | None = Query(default=None),
):
    act = (
        db.query(ScheduledActivity)
        .filter(ScheduledActivity.id == activity_id, ScheduledActivity.user_id == current_user.id)
        .first()
    )
    if not act:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduled activity not found.")

    payload = ScheduledActivityCreate(
        sheet_name=act.sheet_name,
        schedule_date=act.schedule_date,
        day_of_week=target_day or act.day_of_week,
        activity_name=f"{act.activity_name} (Copy)",
        category_id=act.category_id,
        category_name=act.category_name_snapshot,
        description=act.description,
        start_time=act.start_time,
        end_time=act.end_time,
        crosses_midnight=act.crosses_midnight,
        priority=act.priority,  # type: ignore[arg-type]
        expected_output=act.expected_output,
        recurrence_rule=act.recurrence_rule,  # type: ignore[arg-type]
        notes=act.notes,
        active_from=act.active_from,
        active_until=act.active_until,
    )
    return create_scheduled_activity(db, current_user, payload)


@router.post("/activities/{activity_id}/reschedule", response_model=ScheduledActivityResponse, status_code=status.HTTP_201_CREATED)
def reschedule_activity_endpoint(
    activity_id: int,
    payload: RescheduleActivityRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    try:
        return reschedule_activity(db, current_user, activity_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/activities/{activity_id}/status")
def manual_activity_status_endpoint(
    activity_id: int,
    payload: ManualActivityStatusRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    try:
        return set_manual_activity_status(db, current_user, activity_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/activities/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_activity(
    activity_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    apply_from: date | None = Query(default=None),
):
    try:
        archive_scheduled_activity(db, current_user, activity_id, apply_from=apply_from)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/activities/{activity_id}/skip")
def skip_activity_for_date(
    activity_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    schedule_date: date | None = Query(default=None),
    reason: str | None = Query(default=None),
):
    act = (
        db.query(ScheduledActivity)
        .filter(ScheduledActivity.id == activity_id, ScheduledActivity.user_id == current_user.id)
        .first()
    )
    if not act:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduled activity not found.")
    dt = schedule_date or get_user_today(current_user)
    return set_manual_activity_status(
        db,
        current_user,
        activity_id,
        ManualActivityStatusRequest(schedule_date=dt, status="skipped", reason=reason),
    )
