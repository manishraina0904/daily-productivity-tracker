from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import DailyReview, TrackingSession, User
from app.schemas import DailyReviewResponse, DailyReviewUpsert
from app.services.session_service import serialize_session
from app.services.timetable_service import compute_session_elapsed_seconds, get_daily_schedule


def build_factual_daily_summary(db: Session, user: User, review_date: date) -> dict[str, Any]:
    sched = get_daily_schedule(db, user, review_date, serialize_session)
    sessions = (
        db.query(TrackingSession)
        .filter(
            TrackingSession.user_id == user.id,
            TrackingSession.schedule_date == review_date,
            TrackingSession.status != "discarded",
        )
        .order_by(TrackingSession.started_at.asc())
        .all()
    )

    now_utc = datetime.now(timezone.utc)
    completed_work: list[dict[str, Any]] = []
    incomplete_work: list[dict[str, Any]] = []
    carry_forward: list[str] = []
    category_seconds: dict[str, int] = {}

    for item in sched.items:
        if item.status in ("completed", "partially_completed"):
            completed_work.append(
                {
                    "activity": item.activity.activity_name,
                    "category": item.activity.category_name_snapshot,
                    "status": item.status,
                    "planned_minutes": item.activity.planned_duration_minutes,
                    "tracked_minutes": round(item.tracked_seconds / 60.0, 1),
                }
            )
        elif item.status == "leave_exempt":
            continue
        else:
            incomplete_work.append(
                {
                    "activity": item.activity.activity_name,
                    "category": item.activity.category_name_snapshot,
                    "status": item.status,
                    "planned_minutes": item.activity.planned_duration_minutes,
                }
            )
            if item.status not in ("skipped", "rescheduled"):
                carry_forward.append(f"{item.activity.activity_name} ({item.activity.category_name_snapshot})")

    lessons_collected: list[str] = []
    deliverables_collected: list[str] = []
    problems_collected: list[str] = []

    total_tracked_sec = 0
    total_paused_sec = 0
    for s in sessions:
        el = compute_session_elapsed_seconds(s, now_utc)
        total_tracked_sec += el
        total_paused_sec += s.total_paused_seconds
        category_seconds[s.category_name] = category_seconds.get(s.category_name, 0) + el
        if s.completion_report:
            rep = s.completion_report
            if rep.deliverables:
                deliverables_collected.append(f"{s.activity_title}: {rep.deliverables}")
            if rep.problems:
                problems_collected.append(f"{s.activity_title}: {rep.problems}")
            if rep.remaining_work:
                carry_forward.append(f"{s.activity_title}: {rep.remaining_work}")
            if rep.next_session_plan:
                lessons_collected.append(f"{s.activity_title} next: {rep.next_session_plan}")

    category_breakdown = [
        {"category": k, "minutes": round(v / 60.0, 1), "hours": round(v / 3600.0, 2)}
        for k, v in sorted(category_seconds.items(), key=lambda kv: kv[1], reverse=True)
    ]

    return {
        "review_date": review_date.isoformat(),
        "total_planned_minutes": sched.progress.total_planned_minutes,
        "total_tracked_active_minutes": round(total_tracked_sec / 60.0, 1),
        "total_paused_minutes": round(total_paused_sec / 60.0, 1),
        "completed_count": sched.progress.completed_count,
        "total_scheduled": sched.progress.total_scheduled,
        "completed_work": completed_work,
        "incomplete_work": incomplete_work,
        "category_breakdown": category_breakdown,
        "deliverables_recorded": deliverables_collected,
        "problems_recorded": problems_collected,
        "carry_forward_tasks": list(dict.fromkeys(carry_forward)),
        "recommended_next_steps": lessons_collected,
    }


def get_or_preview_daily_review(db: Session, user: User, review_date: date) -> DailyReviewResponse:
    factual = build_factual_daily_summary(db, user, review_date)
    existing = (
        db.query(DailyReview)
        .filter(DailyReview.user_id == user.id, DailyReview.review_date == review_date)
        .first()
    )
    if existing:
        existing.structured_summary_json = json.dumps(factual)
        db.commit()
        db.refresh(existing)
        return DailyReviewResponse(
            id=existing.id,
            review_date=existing.review_date,
            achievements=existing.achievements,
            completed_activities_summary=existing.completed_activities_summary,
            missed_tasks=existing.missed_tasks,
            lessons=existing.lessons,
            built_summary=existing.built_summary,
            job_applications_count=existing.job_applications_count,
            hr_emails_count=existing.hr_emails_count,
            blockers=existing.blockers,
            distractions_summary=existing.distractions_summary,
            tomorrow_priorities=existing.tomorrow_priorities,
            structured_summary=factual,
            created_at=existing.created_at,
            updated_at=existing.updated_at,
        )

    now = datetime.now(timezone.utc)
    return DailyReviewResponse(
        id=0,
        review_date=review_date,
        achievements="",
        completed_activities_summary=", ".join(w["activity"] for w in factual["completed_work"]),
        missed_tasks=", ".join(w["activity"] for w in factual["incomplete_work"]),
        lessons="",
        built_summary="\n".join(factual["deliverables_recorded"]),
        job_applications_count=0,
        hr_emails_count=0,
        blockers="\n".join(factual["problems_recorded"]),
        distractions_summary="",
        tomorrow_priorities="\n".join(factual["carry_forward_tasks"][:5]),
        structured_summary=factual,
        created_at=now,
        updated_at=now,
    )


def upsert_daily_review(db: Session, user: User, payload: DailyReviewUpsert) -> DailyReviewResponse:
    factual = build_factual_daily_summary(db, user, payload.review_date)
    existing = (
        db.query(DailyReview)
        .filter(DailyReview.user_id == user.id, DailyReview.review_date == payload.review_date)
        .first()
    )
    if existing:
        for field in (
            "achievements",
            "completed_activities_summary",
            "missed_tasks",
            "lessons",
            "built_summary",
            "job_applications_count",
            "hr_emails_count",
            "blockers",
            "distractions_summary",
            "tomorrow_priorities",
        ):
            setattr(existing, field, getattr(payload, field))
        existing.structured_summary_json = json.dumps(factual)
        existing.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(existing)
        record = existing
    else:
        record = DailyReview(
            user_id=user.id,
            review_date=payload.review_date,
            achievements=payload.achievements,
            completed_activities_summary=payload.completed_activities_summary,
            missed_tasks=payload.missed_tasks,
            lessons=payload.lessons,
            built_summary=payload.built_summary,
            job_applications_count=payload.job_applications_count,
            hr_emails_count=payload.hr_emails_count,
            blockers=payload.blockers,
            distractions_summary=payload.distractions_summary,
            tomorrow_priorities=payload.tomorrow_priorities,
            structured_summary_json=json.dumps(factual),
        )
        db.add(record)
        db.commit()
        db.refresh(record)

    return DailyReviewResponse(
        id=record.id,
        review_date=record.review_date,
        achievements=record.achievements,
        completed_activities_summary=record.completed_activities_summary,
        missed_tasks=record.missed_tasks,
        lessons=record.lessons,
        built_summary=record.built_summary,
        job_applications_count=record.job_applications_count,
        hr_emails_count=record.hr_emails_count,
        blockers=record.blockers,
        distractions_summary=record.distractions_summary,
        tomorrow_priorities=record.tomorrow_priorities,
        structured_summary=factual,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )
