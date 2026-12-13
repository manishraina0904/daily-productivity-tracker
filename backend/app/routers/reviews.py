from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import DailyReview, User
from app.schemas import DailyReviewResponse, DailyReviewUpsert
from app.services.review_service import get_or_preview_daily_review, upsert_daily_review
from app.services.timetable_service import get_user_today

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.get("", response_model=list[DailyReviewResponse])
def list_reviews(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    rows = (
        db.query(DailyReview)
        .filter(DailyReview.user_id == current_user.id)
        .order_by(DailyReview.review_date.desc())
        .limit(30)
        .all()
    )
    return [get_or_preview_daily_review(db, current_user, r.review_date) for r in rows]


@router.get("/today", response_model=DailyReviewResponse)
def get_today_review(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    return get_or_preview_daily_review(db, current_user, get_user_today(current_user))


@router.get("/{review_date}", response_model=DailyReviewResponse)
def get_review_by_date(
    review_date: date,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    return get_or_preview_daily_review(db, current_user, review_date)


@router.put("", response_model=DailyReviewResponse)
def save_review(
    payload: DailyReviewUpsert,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    return upsert_daily_review(db, current_user, payload)
