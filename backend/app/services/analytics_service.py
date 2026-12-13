from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import Category, TrackingSession, User
from app.services.session_service import serialize_session
from app.services.timetable_service import compute_session_elapsed_seconds, get_daily_schedule, get_user_today


def compute_analytics(
    db: Session,
    user: User,
    start_date: date | None = None,
    end_date: date | None = None,
    category_id: int | None = None,
) -> dict[str, Any]:
    today = get_user_today(user)
    end_d = end_date or today
    start_d = start_date or (end_d - timedelta(days=29))
    if start_d > end_d:
        start_d, end_d = end_d, start_d

    if (end_d - start_d).days > 180:
        start_d = end_d - timedelta(days=180)

    categories = db.query(Category).filter(Category.user_id == user.id).all()
    cat_by_id = {c.id: c for c in categories}

    sessions_q = db.query(TrackingSession).filter(
        TrackingSession.user_id == user.id,
        TrackingSession.schedule_date >= start_d,
        TrackingSession.schedule_date <= end_d,
        TrackingSession.status != "discarded",
    )
    if category_id is not None:
        sessions_q = sessions_q.filter(TrackingSession.category_id == category_id)
    sessions = sessions_q.all()

    now_utc = datetime.now(timezone.utc)

    daily_series: list[dict[str, Any]] = []
    category_totals: dict[str, dict[str, Any]] = {}
    task_perf: dict[str, dict[str, Any]] = {}

    total_planned_minutes = 0
    effective_planned_minutes = 0
    total_tracked_active_seconds = 0
    total_productive_active_seconds = 0
    total_break_active_seconds = 0
    total_paused_seconds = 0
    total_scheduled_tasks = 0
    total_completed_tasks = 0
    total_partial_tasks = 0
    total_missed_tasks = 0
    total_leave_exempt_tasks = 0
    total_incomplete_tasks = 0
    total_leave_days = 0
    total_holiday_days = 0
    ratings: list[int] = []

    sessions_by_day: dict[date, list[TrackingSession]] = {}
    for s in sessions:
        sessions_by_day.setdefault(s.schedule_date, []).append(s)

    curr = start_d
    active_days_count = 0
    working_days_count = 0

    while curr <= end_d:
        sched = get_daily_schedule(db, user, curr, serialize_session)
        day_items = sched.items
        if category_id is not None:
            day_items = [i for i in day_items if i.activity.category_id == category_id]

        is_leave = sched.progress.is_leave_day
        leave_type = sched.progress.leave_type
        if is_leave:
            if leave_type == "holiday":
                total_holiday_days += 1
            else:
                total_leave_days += 1
        else:
            working_days_count += 1

        day_planned_min = sum(i.activity.planned_duration_minutes for i in day_items)
        day_eff_planned_min = 0 if is_leave else sum(
            i.activity.planned_duration_minutes
            for i in day_items
            if i.status not in ("leave_exempt", "rescheduled") and not i.activity.is_break
        )

        day_scheduled_count = len(day_items)
        day_completed_count = sum(1 for i in day_items if i.status == "completed")
        day_partial_count = sum(1 for i in day_items if i.status == "partially_completed")
        day_missed_count = sum(1 for i in day_items if i.status == "missed")
        day_leave_exempt_count = sum(1 for i in day_items if i.status == "leave_exempt")
        day_incomplete_count = max(0, day_scheduled_count - day_completed_count - day_leave_exempt_count)

        for i in day_items:
            t_key = i.activity.activity_name
            if t_key not in task_perf:
                task_perf[t_key] = {
                    "activity_name": t_key,
                    "category": i.activity.category_name_snapshot,
                    "occurrences": 0,
                    "completed": 0,
                    "partially_completed": 0,
                    "missed": 0,
                    "leave_exempt": 0,
                    "planned_minutes": 0,
                    "tracked_minutes": 0.0,
                }
            tp = task_perf[t_key]
            tp["occurrences"] += 1
            tp["planned_minutes"] += i.activity.planned_duration_minutes
            tp["tracked_minutes"] = round(tp["tracked_minutes"] + i.tracked_seconds / 60.0, 1)
            if i.status == "completed":
                tp["completed"] += 1
            elif i.status == "partially_completed":
                tp["partially_completed"] += 1
            elif i.status == "missed":
                tp["missed"] += 1
            elif i.status == "leave_exempt":
                tp["leave_exempt"] += 1

        day_sessions = sessions_by_day.get(curr, [])
        day_active_sec = 0
        day_productive_sec = 0
        day_break_sec = 0
        day_paused_sec = 0

        for s in day_sessions:
            el = compute_session_elapsed_seconds(s, now_utc)
            day_active_sec += el
            day_paused_sec += s.total_paused_seconds
            if s.is_break or is_leave:
                # Never count break or approved leave activity as productive time
                day_break_sec += el if s.is_break else 0
            else:
                day_productive_sec += el

            cat_name = s.category_name or "General"
            cat_obj = cat_by_id.get(s.category_id) if s.category_id else None
            cat_color = cat_obj.color if cat_obj else "#6366f1"
            if cat_name not in category_totals:
                category_totals[cat_name] = {
                    "category": cat_name,
                    "color": cat_color,
                    "is_break": s.is_break,
                    "active_seconds": 0,
                    "paused_seconds": 0,
                    "session_count": 0,
                }
            category_totals[cat_name]["active_seconds"] += el
            category_totals[cat_name]["paused_seconds"] += s.total_paused_seconds
            category_totals[cat_name]["session_count"] += 1

            if s.completion_report and s.completion_report.productivity_rating:
                ratings.append(s.completion_report.productivity_rating)

        day_untracked_sec = max(0, day_eff_planned_min * 60 - day_productive_sec) if not is_leave else 0
        if day_productive_sec > 0:
            active_days_count += 1

        total_planned_minutes += day_planned_min
        effective_planned_minutes += day_eff_planned_min
        total_tracked_active_seconds += day_active_sec
        total_productive_active_seconds += day_productive_sec
        total_break_active_seconds += day_break_sec
        total_paused_seconds += day_paused_sec
        total_scheduled_tasks += day_scheduled_count
        total_completed_tasks += day_completed_count
        total_partial_tasks += day_partial_count
        total_missed_tasks += day_missed_count
        total_leave_exempt_tasks += day_leave_exempt_count
        total_incomplete_tasks += day_incomplete_count

        non_exempt_day = max(0, day_scheduled_count - day_leave_exempt_count)
        day_comp_rate = (
            round(((day_completed_count + 0.5 * day_partial_count) / non_exempt_day) * 100.0, 1)
            if non_exempt_day > 0 and not is_leave
            else 0.0
        )

        daily_series.append(
            {
                "date": curr.isoformat(),
                "weekday": curr.strftime("%a"),
                "planned_hours": round(day_planned_min / 60.0, 2),
                "effective_planned_hours": round(day_eff_planned_min / 60.0, 2),
                "tracked_active_hours": round(day_active_sec / 3600.0, 2),
                "productive_hours": round(day_productive_sec / 3600.0, 2),
                "break_hours": round(day_break_sec / 3600.0, 2),
                "paused_hours": round(day_paused_sec / 3600.0, 2),
                "untracked_scheduled_hours": round(day_untracked_sec / 3600.0, 2),
                "scheduled_tasks": day_scheduled_count,
                "completed_tasks": day_completed_count,
                "partially_completed_tasks": day_partial_count,
                "missed_tasks": day_missed_count,
                "leave_exempt_tasks": day_leave_exempt_count,
                "is_leave_day": is_leave,
                "leave_type": leave_type,
                "completion_rate": day_comp_rate,
            }
        )
        curr += timedelta(days=1)

    total_days = (end_d - start_d).days + 1
    total_untracked_scheduled_seconds = max(0, effective_planned_minutes * 60 - total_productive_active_seconds)

    cat_dist = []
    for c in sorted(category_totals.values(), key=lambda x: x["active_seconds"], reverse=True):
        pct = round((c["active_seconds"] / total_tracked_active_seconds) * 100.0, 1) if total_tracked_active_seconds > 0 else 0.0
        cat_dist.append(
            {
                **c,
                "active_hours": round(c["active_seconds"] / 3600.0, 2),
                "percentage_of_tracked": pct,
            }
        )

    most_productive_day = max(daily_series, key=lambda d: d["productive_hours"], default=None)
    most_time_category = next((c for c in cat_dist if not c["is_break"]), cat_dist[0] if cat_dist else None)

    # Weekly summaries grouped by ISO week
    weekly_map: dict[str, dict[str, Any]] = {}
    monthly_map: dict[str, dict[str, Any]] = {}
    for d in daily_series:
        dt_obj = date.fromisoformat(d["date"])
        iso_year, iso_week, _ = dt_obj.isocalendar()
        wk_key = f"{iso_year}-W{iso_week:02d}"
        mo_key = d["date"][:7]

        for target_map, key_val, field_name in ((weekly_map, wk_key, "week"), (monthly_map, mo_key, "month")):
            if key_val not in target_map:
                target_map[key_val] = {
                    field_name: key_val,
                    "planned_hours": 0.0,
                    "effective_planned_hours": 0.0,
                    "tracked_active_hours": 0.0,
                    "productive_hours": 0.0,
                    "break_hours": 0.0,
                    "paused_hours": 0.0,
                    "scheduled_tasks": 0,
                    "completed_tasks": 0,
                    "partially_completed_tasks": 0,
                    "missed_tasks": 0,
                    "leave_days": 0,
                }
            bucket = target_map[key_val]
            bucket["planned_hours"] = round(bucket["planned_hours"] + d["planned_hours"], 2)
            bucket["effective_planned_hours"] = round(bucket["effective_planned_hours"] + d["effective_planned_hours"], 2)
            bucket["tracked_active_hours"] = round(bucket["tracked_active_hours"] + d["tracked_active_hours"], 2)
            bucket["productive_hours"] = round(bucket["productive_hours"] + d["productive_hours"], 2)
            bucket["break_hours"] = round(bucket["break_hours"] + d["break_hours"], 2)
            bucket["paused_hours"] = round(bucket["paused_hours"] + d["paused_hours"], 2)
            bucket["scheduled_tasks"] += d["scheduled_tasks"]
            bucket["completed_tasks"] += d["completed_tasks"]
            bucket["partially_completed_tasks"] += d["partially_completed_tasks"]
            bucket["missed_tasks"] += d["missed_tasks"]
            if d["is_leave_day"]:
                bucket["leave_days"] += 1

    learning_sec = sum(c["active_seconds"] for c in cat_dist if "learn" in c["category"].lower() or "claude" in c["category"].lower() or "course" in c["category"].lower())
    project_sec = sum(c["active_seconds"] for c in cat_dist if "project" in c["category"].lower())
    job_sec = sum(c["active_seconds"] for c in cat_dist if "job" in c["category"].lower() or "career" in c["category"].lower() or "hr" in c["category"].lower())

    consistency_score = round((active_days_count / max(1, working_days_count)) * 100.0, 1) if working_days_count > 0 else 0.0
    non_exempt_tasks = max(0, total_scheduled_tasks - total_leave_exempt_tasks)
    task_completion_rate = (
        round(((total_completed_tasks + 0.5 * total_partial_tasks) / non_exempt_tasks) * 100.0, 1)
        if non_exempt_tasks > 0
        else 0.0
    )
    productivity_percentage = (
        round(min(100.0, (total_productive_active_seconds / (effective_planned_minutes * 60)) * 100.0), 1)
        if effective_planned_minutes > 0
        else task_completion_rate
    )
    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else None

    return {
        "range": {
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "total_days": total_days,
            "working_days": working_days_count,
            "active_tracking_days": active_days_count,
        },
        "summary": {
            "total_planned_hours": round(total_planned_minutes / 60.0, 2),
            "effective_planned_hours": round(effective_planned_minutes / 60.0, 2),
            "total_tracked_active_hours": round(total_tracked_active_seconds / 3600.0, 2),
            "total_productive_hours": round(total_productive_active_seconds / 3600.0, 2),
            "total_break_hours": round(total_break_active_seconds / 3600.0, 2),
            "total_paused_hours": round(total_paused_seconds / 3600.0, 2),
            "total_untracked_scheduled_hours": round(total_untracked_scheduled_seconds / 3600.0, 2),
            "total_scheduled_tasks": total_scheduled_tasks,
            "total_completed_tasks": total_completed_tasks,
            "total_partially_completed_tasks": total_partial_tasks,
            "total_missed_tasks": total_missed_tasks,
            "total_leave_exempt_tasks": total_leave_exempt_tasks,
            "total_incomplete_tasks": total_incomplete_tasks,
            "total_leave_days": total_leave_days,
            "total_holiday_days": total_holiday_days,
            "scheduled_task_completion_rate": task_completion_rate,
            "productivity_percentage": productivity_percentage,
            "tracking_consistency_rate": consistency_score,
            "average_self_rating": avg_rating,
            "learning_hours": round(learning_sec / 3600.0, 2),
            "project_hours": round(project_sec / 3600.0, 2),
            "job_search_hours": round(job_sec / 3600.0, 2),
            "most_productive_day": most_productive_day,
            "most_time_consuming_category": most_time_category,
        },
        "daily_series": daily_series,
        "weekly_series": list(weekly_map.values()),
        "monthly_series": list(monthly_map.values()),
        "task_wise_performance": sorted(task_perf.values(), key=lambda x: x["planned_minutes"], reverse=True),
        "category_distribution": cat_dist,
    }
