from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import get_settings
from app.database import get_db
from app.models import User
from app.schemas import LeaveRecordCreate, LeaveRecordResponse
from app.services.timetable_service import (
    delete_leave_day,
    get_user_today,
    list_leave_records,
    reconcile_missed_tasks_for_date,
    set_leave_day,
    sync_master_timetable,
)

settings = get_settings()
router = APIRouter(tags=["leave-and-cron"])


@router.get("/leave", response_model=list[LeaveRecordResponse])
def get_leaves(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    return list_leave_records(db, current_user)


@router.put("/leave", response_model=LeaveRecordResponse)
def upsert_leave(
    payload: LeaveRecordCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    return set_leave_day(db, current_user, payload)


@router.delete("/leave/{leave_date}", status_code=status.HTTP_204_NO_CONTENT)
def remove_leave(
    leave_date: date,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    delete_leave_day(db, current_user, leave_date)


@router.post("/cron/reconcile")
@router.get("/cron/reconcile")
def reconcile_recent_days(
    db: Annotated[Session, Depends(get_db)],
    authorization: str | None = Header(default=None),
):
    """
    Endpoint for scheduled external cron (or Vercel Cron) + timestamp reconciliation.
    If CRON_SECRET is configured, requires `Bearer <CRON_SECRET>`.
    """
    if settings.cron_secret:
        expected = f"Bearer {settings.cron_secret}"
        if authorization != expected:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid cron secret.")

    users = db.query(User).all()
    total_missed = 0
    total_exempt = 0
    for u in users:
        sync_master_timetable(db, u)
        today = get_user_today(u)
        for offset in range(7):
            res = reconcile_missed_tasks_for_date(db, u, today - timedelta(days=offset))
            total_missed += res["missed_marked"]
            total_exempt += res["leave_exempt_marked"]
    return {"status": "ok", "missed_marked": total_missed, "leave_exempt_marked": total_exempt}
