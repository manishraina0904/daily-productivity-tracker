from __future__ import annotations

import calendar
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    Category,
    DailyActivityStatus,
    LeaveRecord,
    ScheduledActivity,
    TimetableVersion,
    TrackingSession,
    User,
)
from app.schemas import (
    DailyProgressSummary,
    DailyScheduleItemResponse,
    DailyScheduleResponse,
    LeaveRecordCreate,
    LeaveRecordResponse,
    ManualActivityStatusRequest,
    MasterSyncResultResponse,
    RescheduleActivityRequest,
    ScheduledActivityCreate,
    ScheduledActivityResponse,
    ScheduledActivityUpdate,
    TimetableVersionResponse,
    YearCalendarResponse,
    YearDaySummary,
)
from app.services.audit_service import record_audit_log
from app.services.excel_service import (
    compute_file_sha256,
    extract_weekly_focus,
    parse_master_excel_workbook,
    read_master_timetable_file,
    time_to_minutes,
)

settings = get_settings()

COLOR_PALETTE = [
    "#3b82f6",
    "#6366f1",
    "#8b5cf6",
    "#06b6d4",
    "#10b981",
    "#14b8a6",
    "#f59e0b",
    "#ec4899",
    "#84cc16",
    "#f97316",
]


def get_user_tz(user: User) -> ZoneInfo:
    try:
        return ZoneInfo(user.timezone or "UTC")
    except Exception:
        return ZoneInfo("UTC")


def get_user_now(user: User) -> datetime:
    return datetime.now(timezone.utc).astimezone(get_user_tz(user))


def get_user_today(user: User) -> date:
    return get_user_now(user).date()


def _infer_is_break(name: str) -> bool:
    low = name.lower()
    return any(tok in low for tok in ("break", "meal", "lunch", "dinner", "breakfast", "rest", "nap", "walk"))


def resolve_or_create_category(db: Session, user_id: int, category_name: str | None, category_id: int | None = None) -> Category:
    if category_id is not None:
        cat = db.query(Category).filter(Category.id == category_id, Category.user_id == user_id).first()
        if cat:
            return cat

    clean_name = (category_name or "General").strip() or "General"
    existing = db.query(Category).filter(Category.user_id == user_id).all()
    for c in existing:
        if c.name.lower() == clean_name.lower():
            return c

    color = COLOR_PALETTE[len(existing) % len(COLOR_PALETTE)]
    new_cat = Category(
        user_id=user_id,
        name=clean_name,
        color=color,
        is_break=_infer_is_break(clean_name),
        sort_order=len(existing),
    )
    db.add(new_cat)
    db.flush()
    return new_cat


def _version_to_response(db: Session, version: TimetableVersion) -> TimetableVersionResponse:
    count = (
        db.query(ScheduledActivity)
        .filter(
            ScheduledActivity.timetable_version_id == version.id,
            ScheduledActivity.is_archived.is_(False),
        )
        .count()
    )
    try:
        sheets_list = json.loads(version.sheets_imported or "[]")
        if not isinstance(sheets_list, list):
            sheets_list = [version.sheet_name]
    except Exception:
        sheets_list = [version.sheet_name]

    has_file = bool(version.stored_file_bytes or (version.stored_file_path and Path(version.stored_file_path).exists()))
    return TimetableVersionResponse(
        id=version.id,
        version_number=version.version_number,
        timetable_name=version.timetable_name or version.source_filename,
        source_filename=version.source_filename,
        has_stored_file=has_file,
        file_hash=version.file_hash,
        file_size_bytes=version.file_size_bytes or 0,
        sheet_name=version.sheet_name,
        sheets_imported=sheets_list,
        unique_dates_count=version.unique_dates_count or 0,
        uploaded_at=version.uploaded_at,
        last_modified_at=version.last_modified_at or version.uploaded_at,
        effective_from=version.effective_from,
        is_active=version.is_active,
        notes=version.notes,
        activity_count=count,
    )


def get_active_version(db: Session, user_id: int) -> TimetableVersion | None:
    return (
        db.query(TimetableVersion)
        .filter(
            TimetableVersion.user_id == user_id,
            TimetableVersion.is_active.is_(True),
        )
        .order_by(desc(TimetableVersion.version_number))
        .first()
    )


def get_version_for_date(db: Session, user_id: int, target_date: date, user_today: date | None = None) -> TimetableVersion | None:
    # Prefer the version that was effective on target_date so historical reports never change
    # when master_timetable.xlsx is updated later!
    matched = (
        db.query(TimetableVersion)
        .filter(
            TimetableVersion.user_id == user_id,
            TimetableVersion.effective_from <= target_date,
        )
        .order_by(desc(TimetableVersion.effective_from), desc(TimetableVersion.version_number))
        .first()
    )
    if matched:
        return matched
    return get_active_version(db, user_id)


def get_latest_version(db: Session, user_id: int) -> TimetableVersion | None:
    return (
        db.query(TimetableVersion)
        .filter(TimetableVersion.user_id == user_id)
        .order_by(desc(TimetableVersion.version_number))
        .first()
    )


def sync_master_timetable(
    db: Session,
    user: User,
    force: bool = False,
    file_bytes: bytes | None = None,
    filename: str | None = None,
    effective_from: date | None = None,
) -> MasterSyncResultResponse:
    """
    Safely synchronize the user's timetable from backend/data/master_timetable.xlsx (or provided bytes).
    - Skips if SHA-256 hash matches current active version and force=False.
    - Preserves all prior TimetableVersion records, TrackingSessions, CompletionReports, and DailyActivityStatuses.
    - Never duplicates existing tasks.
    """
    from_disk = file_bytes is None
    if from_disk:
        try:
            file_bytes, resolved_name = read_master_timetable_file(settings.master_timetable_path)
            filename = filename or resolved_name
        except FileNotFoundError as exc:
            return MasterSyncResultResponse(synced=False, reason=str(exc), version=None, warnings=[str(exc)])
    else:
        filename = filename or "master_timetable.xlsx"

    file_hash = compute_file_sha256(file_bytes)
    active = get_active_version(db, user.id)

    if from_disk and not force:
        latest_disk_ver = (
            db.query(TimetableVersion)
            .filter(
                TimetableVersion.user_id == user.id,
                TimetableVersion.notes.like("Auto-synced from disk:%"),
            )
            .order_by(desc(TimetableVersion.version_number))
            .first()
        )
        if latest_disk_ver and latest_disk_ver.file_hash == file_hash:
            return MasterSyncResultResponse(
                synced=False,
                reason="Master Excel timetable is unchanged since last sync.",
                version=_version_to_response(db, active) if active else None,
            )
    elif active and active.file_hash == file_hash and not force:
        return MasterSyncResultResponse(
            synced=False,
            reason="Master Excel timetable is unchanged since last sync.",
            version=_version_to_response(db, active),
        )

    parsed = parse_master_excel_workbook(file_bytes, filename)
    valid_rows = [r for r in parsed.rows if not r.errors]
    if not valid_rows:
        raise ValueError("Master Excel workbook contains no valid activity rows.")

    latest = get_latest_version(db, user.id)
    next_ver_num = (latest.version_number + 1) if latest else 1

    # Initial sync covers all prior/full-year dates; subsequent updates take effect from user's today (preserving past days' v1)
    eff_date = effective_from or (date(2000, 1, 1) if latest is None else get_user_today(user))

    db.query(TimetableVersion).filter(
        TimetableVersion.user_id == user.id,
        TimetableVersion.is_active.is_(True),
    ).update({"is_active": False})

    sheets_used = parsed.sheets_processed or ["Timetable"]
    unique_dates = {r.schedule_date for r in valid_rows if r.schedule_date is not None}

    version = TimetableVersion(
        user_id=user.id,
        version_number=next_ver_num,
        timetable_name=Path(filename).stem.replace("_", " ").title(),
        source_filename=filename,
        stored_file_bytes=file_bytes,
        file_hash=file_hash,
        file_size_bytes=len(file_bytes),
        sheet_name=sheets_used[0],
        sheets_imported=json.dumps(sheets_used),
        unique_dates_count=len(unique_dates),
        effective_from=eff_date,
        is_active=True,
        notes=(
            f"Auto-synced from disk: {filename} (sha256:{file_hash[:12]})"
            if from_disk
            else f"Synced from workbook: {filename} (sha256:{file_hash[:12]})"
        ),
    )
    db.add(version)
    db.flush()

    existing_cats = db.query(Category).filter(Category.user_id == user.id).all()
    cat_cache = {c.name.lower(): c for c in existing_cats}

    for row in valid_rows:
        clean_cat = (row.category or "General").strip() or "General"
        cat = cat_cache.get(clean_cat.lower())
        if not cat:
            cat = Category(
                user_id=user.id,
                name=clean_cat,
                color=COLOR_PALETTE[len(cat_cache) % len(COLOR_PALETTE)],
                is_break=_infer_is_break(clean_cat),
                sort_order=len(cat_cache),
            )
            db.add(cat)
            db.flush()
            cat_cache[clean_cat.lower()] = cat

        s_min = time_to_minutes(row.start_time)
        e_min = time_to_minutes(row.end_time)
        duration = row.planned_duration_minutes or ((1440 - s_min) + e_min if e_min < s_min else max(1, e_min - s_min))

        act = ScheduledActivity(
            timetable_version_id=version.id,
            user_id=user.id,
            sheet_name=row.sheet_name,
            schedule_date=row.schedule_date,
            day_of_week=row.day_of_week,
            activity_name=row.activity_name.strip(),
            category_id=cat.id,
            category_name_snapshot=cat.name,
            description=row.description or None,
            start_time=row.start_time,
            end_time=row.end_time,
            crosses_midnight=row.crosses_midnight or (e_min < s_min),
            planned_duration_minutes=duration,
            priority=row.priority if row.priority in ("High", "Medium", "Low") else "Medium",
            expected_output=row.expected_output or None,
            recurrence_rule=row.recurrence_rule if row.recurrence_rule in ("Dated", "Daily", "Weekly", "Once") else "Daily",
            notes=row.notes or None,
            active_from=row.schedule_date or eff_date,
            active_until=None,
            is_archived=False,
        )
        db.add(act)

    db.flush()

    # Re-link today's completed/active sessions cleanly to matching activities in the new version
    # if they share the same activity_name so today's dashboard preserves completed/in-progress state
    if latest is not None:
        user_today = get_user_today(user)
        new_acts = (
            db.query(ScheduledActivity)
            .filter(ScheduledActivity.timetable_version_id == version.id)
            .all()
        )
        new_by_name = {a.activity_name.lower(): a for a in new_acts}
        today_sessions = (
            db.query(TrackingSession)
            .filter(
                TrackingSession.user_id == user.id,
                TrackingSession.schedule_date >= user_today,
                TrackingSession.is_unscheduled.is_(False),
                TrackingSession.status != "discarded",
            )
            .all()
        )
        for ts in today_sessions:
            match = new_by_name.get(ts.activity_title.lower())
            if match:
                ts.activity_id = match.id

    record_audit_log(
        db,
        user_id=user.id,
        entity_type="timetable_version",
        entity_id=version.id,
        action="master_excel_sync",
        old_value={"previous_version": active.version_number if active else None, "previous_hash": active.file_hash if active else None},
        new_value={
            "version_number": next_ver_num,
            "source_filename": filename,
            "file_hash": file_hash,
            "effective_from": eff_date.isoformat(),
            "activity_count": len(valid_rows),
        },
        reason="Automatic synchronization from master Excel timetable",
    )
    db.commit()
    db.refresh(version)

    return MasterSyncResultResponse(
        synced=True,
        reason=f"Synchronized version {next_ver_num} ({len(valid_rows)} activities) from {filename}.",
        version=_version_to_response(db, version),
        warnings=parsed.global_warnings,
    )


def restore_timetable_version(db: Session, user: User, version_id: int) -> TimetableVersionResponse:
    ver = (
        db.query(TimetableVersion)
        .filter(TimetableVersion.id == version_id, TimetableVersion.user_id == user.id)
        .first()
    )
    if not ver:
        raise ValueError("Timetable version not found.")

    prev_active = get_active_version(db, user.id)
    db.query(TimetableVersion).filter(TimetableVersion.user_id == user.id).update({"is_active": False})
    ver.is_active = True
    ver.effective_from = get_user_today(user)
    ver.last_modified_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        user_id=user.id,
        entity_type="timetable_version",
        entity_id=ver.id,
        action="restore_version",
        old_value={"active_version": prev_active.version_number if prev_active else None},
        new_value={"active_version": ver.version_number, "source_filename": ver.source_filename},
        reason=f"Restored timetable version {ver.version_number}",
    )
    db.commit()
    db.refresh(ver)
    return _version_to_response(db, ver)


def _activity_matches_date(act: ScheduledActivity, target_date: date, target_weekday: str) -> bool:
    if act.is_archived:
        return False
    if act.schedule_date is not None:
        return act.schedule_date == target_date
    if act.active_from > target_date:
        return False
    if act.active_until is not None and act.active_until < target_date:
        return False

    rule = (act.recurrence_rule or "Daily").lower()
    if rule == "daily":
        return True
    if rule == "weekly":
        return act.day_of_week == "Daily" or act.day_of_week.lower() == target_weekday.lower()
    if rule == "once":
        if act.day_of_week == "Daily":
            return act.active_from == target_date
        return (
            act.day_of_week.lower() == target_weekday.lower()
            and act.active_from <= target_date <= (act.active_from + timedelta(days=6))
        )
    return act.day_of_week == "Daily" or act.day_of_week.lower() == target_weekday.lower()


def activity_to_response(act: ScheduledActivity, categories_by_id: dict[int, Category]) -> ScheduledActivityResponse:
    cat = categories_by_id.get(act.category_id) if act.category_id else None
    cat_name = cat.name if cat else act.category_name_snapshot
    cat_color = cat.color if cat else "#6366f1"
    is_break = cat.is_break if cat else _infer_is_break(cat_name)
    return ScheduledActivityResponse(
        id=act.id,
        timetable_version_id=act.timetable_version_id,
        sheet_name=act.sheet_name or "Timetable",
        schedule_date=act.schedule_date,
        day_of_week=act.day_of_week,
        activity_name=act.activity_name,
        category_id=act.category_id,
        category_name_snapshot=cat_name,
        category_color=cat_color,
        is_break=is_break,
        description=act.description,
        start_time=act.start_time,
        end_time=act.end_time,
        crosses_midnight=act.crosses_midnight,
        planned_duration_minutes=act.planned_duration_minutes,
        priority=act.priority,
        expected_output=act.expected_output,
        recurrence_rule=act.recurrence_rule,
        notes=act.notes,
        active_from=act.active_from,
        active_until=act.active_until,
    )


def compute_session_elapsed_seconds(session: TrackingSession, now_utc: datetime | None = None) -> int:
    now = now_utc or datetime.now(timezone.utc)
    elapsed = session.accumulated_active_seconds
    if session.status == "running" and session.last_resumed_at is not None:
        last_resumed = session.last_resumed_at
        if last_resumed.tzinfo is None:
            last_resumed = last_resumed.replace(tzinfo=timezone.utc)
        delta = max(0, int((now - last_resumed).total_seconds()))
        elapsed += delta
    return elapsed


def _upsert_daily_status(
    db: Session,
    user_id: int,
    act: ScheduledActivity,
    target_date: date,
    status_val: str,
    reason: str | None,
    auto_detected: bool,
) -> DailyActivityStatus:
    existing = (
        db.query(DailyActivityStatus)
        .filter(
            DailyActivityStatus.user_id == user_id,
            DailyActivityStatus.activity_id == act.id,
            DailyActivityStatus.schedule_date == target_date,
        )
        .first()
    )
    now_utc = datetime.now(timezone.utc)
    if existing:
        existing.status = status_val
        existing.reason = reason
        existing.auto_detected = auto_detected
        existing.updated_at = now_utc
        return existing

    rec = DailyActivityStatus(
        user_id=user_id,
        timetable_version_id=act.timetable_version_id,
        activity_id=act.id,
        schedule_date=target_date,
        status=status_val,
        activity_name_snapshot=act.activity_name,
        category_name_snapshot=act.category_name_snapshot,
        start_time_snapshot=act.start_time,
        end_time_snapshot=act.end_time,
        planned_duration_minutes_snapshot=act.planned_duration_minutes,
        auto_detected=auto_detected,
        reason=reason,
        updated_at=now_utc,
    )
    db.add(rec)
    return rec


def reconcile_missed_tasks_for_date(db: Session, user: User, target_date: date) -> dict[str, int]:
    """
    Timestamp-based reconciliation for target_date:
    - Marks uncompleted activities on Leave/Holiday dates as 'leave_exempt'.
    - Marks uncompleted activities past end_time + grace period (or past dates) as 'missed'.
    - Never alters completed, partially_completed, in-progress, or rescheduled tasks.
    """
    user_now = get_user_now(user)
    user_today = user_now.date()
    now_minutes = user_now.hour * 60 + user_now.minute
    grace = max(0, settings.missed_grace_minutes)

    version = get_version_for_date(db, user.id, target_date, user_today=user_today)
    if not version:
        return {"missed_marked": 0, "leave_exempt_marked": 0}

    weekday = target_date.strftime("%A")
    acts = (
        db.query(ScheduledActivity)
        .filter(
            ScheduledActivity.timetable_version_id == version.id,
            ScheduledActivity.user_id == user.id,
            ScheduledActivity.is_archived.is_(False),
        )
        .all()
    )
    day_acts = [a for a in acts if _activity_matches_date(a, target_date, weekday)]
    if not day_acts:
        return {"missed_marked": 0, "leave_exempt_marked": 0}

    leave_rec = (
        db.query(LeaveRecord)
        .filter(LeaveRecord.user_id == user.id, LeaveRecord.leave_date == target_date)
        .first()
    )

    sessions = (
        db.query(TrackingSession)
        .filter(
            TrackingSession.user_id == user.id,
            TrackingSession.schedule_date == target_date,
            TrackingSession.status != "discarded",
        )
        .all()
    )
    sessions_by_act: dict[int, list[TrackingSession]] = {}
    for s in sessions:
        if s.activity_id is not None:
            sessions_by_act.setdefault(s.activity_id, []).append(s)

    overrides = (
        db.query(DailyActivityStatus)
        .filter(
            DailyActivityStatus.user_id == user.id,
            DailyActivityStatus.schedule_date == target_date,
        )
        .all()
    )
    override_by_act = {o.activity_id: o for o in overrides if o.activity_id is not None}

    missed_marked = 0
    leave_exempt_marked = 0
    changed = False

    for act in day_acts:
        act_sessions = sessions_by_act.get(act.id, [])
        has_any_active_or_done = any(
            s.status in ("running", "paused", "awaiting_report", "completed") for s in act_sessions
        )
        if has_any_active_or_done:
            continue

        ov = override_by_act.get(act.id)
        if leave_rec:
            if ov is None or (ov.auto_detected and ov.status == "missed"):
                _upsert_daily_status(
                    db,
                    user.id,
                    act,
                    target_date,
                    "leave_exempt",
                    leave_rec.reason or f"Marked as {leave_rec.leave_type}",
                    auto_detected=True,
                )
                leave_exempt_marked += 1
                changed = True
            continue

        # If leave was removed and an auto leave_exempt exists, clean it up before checking missed
        if ov and ov.auto_detected and ov.status == "leave_exempt":
            db.delete(ov)
            ov = None
            changed = True

        if ov is not None:
            continue

        if target_date > user_today:
            continue

        is_past_grace = (
            target_date < user_today
            or (
                target_date == user_today
                and not act.crosses_midnight
                and now_minutes > time_to_minutes(act.end_time) + grace
            )
        )
        if is_past_grace:
            _upsert_daily_status(
                db,
                user.id,
                act,
                target_date,
                "missed",
                f"Automatically marked missed after {act.end_time} (+{grace}m grace period)",
                auto_detected=True,
            )
            missed_marked += 1
            changed = True

    if changed:
        db.commit()

    return {"missed_marked": missed_marked, "leave_exempt_marked": leave_exempt_marked}


def get_daily_schedule(db: Session, user: User, target_date: date, session_serializer) -> DailyScheduleResponse:
    # Auto-sync master Excel if file on disk/deployment changed
    sync_master_timetable(db, user)
    # Reconcile missed / leave-exempt statuses based on server timestamps
    reconcile_missed_tasks_for_date(db, user, target_date)

    user_now = get_user_now(user)
    user_today = user_now.date()
    now_hhmm = user_now.strftime("%H:%M")
    weekday = target_date.strftime("%A")

    version = get_version_for_date(db, user.id, target_date, user_today=user_today)
    categories = db.query(Category).filter(Category.user_id == user.id).all()
    categories_by_id = {c.id: c for c in categories}

    leave_rec = (
        db.query(LeaveRecord)
        .filter(LeaveRecord.user_id == user.id, LeaveRecord.leave_date == target_date)
        .first()
    )

    activities: list[ScheduledActivity] = []
    if version:
        all_ver_acts = (
            db.query(ScheduledActivity)
            .filter(
                ScheduledActivity.timetable_version_id == version.id,
                ScheduledActivity.user_id == user.id,
                ScheduledActivity.is_archived.is_(False),
            )
            .all()
        )
        activities = [a for a in all_ver_acts if _activity_matches_date(a, target_date, weekday)]
        activities.sort(key=lambda a: (time_to_minutes(a.start_time), a.id))

    sessions_today = (
        db.query(TrackingSession)
        .filter(
            TrackingSession.user_id == user.id,
            TrackingSession.schedule_date == target_date,
            TrackingSession.status != "discarded",
        )
        .order_by(TrackingSession.started_at.asc())
        .all()
    )

    sessions_by_act: dict[int, list[TrackingSession]] = {}
    unscheduled: list[TrackingSession] = []
    for s in sessions_today:
        if s.activity_id is not None and not s.is_unscheduled:
            sessions_by_act.setdefault(s.activity_id, []).append(s)
        else:
            unscheduled.append(s)

    overrides = (
        db.query(DailyActivityStatus)
        .filter(
            DailyActivityStatus.user_id == user.id,
            DailyActivityStatus.schedule_date == target_date,
        )
        .all()
    )
    override_by_act = {o.activity_id: o for o in overrides if o.activity_id is not None}

    items: list[DailyScheduleItemResponse] = []
    now_utc = datetime.now(timezone.utc)

    completed_count = 0
    partially_completed_count = 0
    in_progress_count = 0
    pending_count = 0
    skipped_count = 0
    overdue_count = 0
    missed_count = 0
    leave_exempt_count = 0
    total_planned_minutes = 0
    effective_planned_minutes = 0
    total_tracked_active_seconds = 0
    productive_active_seconds = 0
    break_active_seconds = 0
    total_paused_seconds = 0

    for act in activities:
        act_resp = activity_to_response(act, categories_by_id)
        act_sessions = sessions_by_act.get(act.id, [])
        override = override_by_act.get(act.id)

        tracked_sec = sum(compute_session_elapsed_seconds(s, now_utc) for s in act_sessions)
        paused_sec = sum(s.total_paused_seconds for s in act_sessions)
        latest = act_sessions[-1] if act_sessions else None
        has_report = any(s.completion_report is not None for s in act_sessions)
        report_id = next((s.completion_report.id for s in reversed(act_sessions) if s.completion_report is not None), None)
        latest_report_status = next(
            (s.completion_report.completion_status for s in reversed(act_sessions) if s.completion_report is not None),
            None,
        )

        status_reason = override.reason if override else None
        auto_det = override.auto_detected if override else False

        if latest and latest.status == "running":
            status_val = "in_progress"
            in_progress_count += 1
        elif latest and latest.status == "paused":
            status_val = "paused"
            in_progress_count += 1
        elif latest and latest.status == "awaiting_report":
            status_val = "awaiting_report"
            in_progress_count += 1
        elif override and override.status in ("completed", "partially_completed"):
            status_val = override.status
            if status_val == "partially_completed":
                partially_completed_count += 1
            else:
                completed_count += 1
        elif any(s.status == "completed" for s in act_sessions):
            if latest_report_status == "Partially completed":
                status_val = "partially_completed"
                partially_completed_count += 1
            else:
                status_val = "completed"
                completed_count += 1
        elif override and override.status == "leave_exempt":
            status_val = "leave_exempt"
            leave_exempt_count += 1
        elif override and override.status == "missed":
            status_val = "missed"
            missed_count += 1
        elif override and override.status == "rescheduled":
            status_val = "rescheduled"
            skipped_count += 1
        elif override and override.status == "skipped":
            status_val = "skipped"
            skipped_count += 1
        elif target_date == user_today and not act.crosses_midnight and time_to_minutes(now_hhmm) > time_to_minutes(act.end_time):
            status_val = "overdue"
            overdue_count += 1
            pending_count += 1
        else:
            status_val = "upcoming"
            pending_count += 1

        planned_sec = max(1, act.planned_duration_minutes * 60)
        completion_pct = round(min(100.0, (tracked_sec / planned_sec) * 100.0), 1)

        total_planned_minutes += act.planned_duration_minutes
        if status_val not in ("leave_exempt", "rescheduled") and not leave_rec:
            effective_planned_minutes += act.planned_duration_minutes

        total_tracked_active_seconds += tracked_sec
        if act_resp.is_break:
            break_active_seconds += tracked_sec
        else:
            productive_active_seconds += tracked_sec
        total_paused_seconds += paused_sec

        items.append(
            DailyScheduleItemResponse(
                activity=act_resp,
                schedule_date=target_date,
                status=status_val,
                tracked_seconds=tracked_sec,
                paused_seconds=paused_sec,
                completion_percentage=completion_pct,
                latest_session_id=latest.id if latest else None,
                has_report=has_report,
                report_id=report_id,
                status_reason=status_reason,
                auto_detected=auto_det,
            )
        )

    for us in unscheduled:
        el = compute_session_elapsed_seconds(us, now_utc)
        total_tracked_active_seconds += el
        if us.is_break:
            break_active_seconds += el
        else:
            productive_active_seconds += el
        total_paused_seconds += us.total_paused_seconds

    next_activity = select_next_activity(items)

    total_scheduled = len(items)
    non_exempt_total = max(0, total_scheduled - leave_exempt_count)
    ratio = (
        round(((completed_count + 0.5 * partially_completed_count) / non_exempt_total) * 100.0, 1)
        if non_exempt_total > 0
        else 0.0
    )

    progress = DailyProgressSummary(
        schedule_date=target_date,
        total_scheduled=total_scheduled,
        completed_count=completed_count,
        partially_completed_count=partially_completed_count,
        in_progress_count=in_progress_count,
        pending_count=pending_count,
        skipped_count=skipped_count,
        overdue_count=overdue_count,
        missed_count=missed_count,
        leave_exempt_count=leave_exempt_count,
        is_leave_day=leave_rec is not None,
        leave_type=leave_rec.leave_type if leave_rec else None,
        leave_reason=leave_rec.reason if leave_rec else None,
        total_planned_minutes=total_planned_minutes,
        effective_planned_minutes=effective_planned_minutes,
        total_tracked_active_seconds=total_tracked_active_seconds,
        productive_active_seconds=productive_active_seconds,
        break_active_seconds=break_active_seconds,
        total_paused_seconds=total_paused_seconds,
        scheduled_completion_ratio=ratio,
        has_timetable=version is not None and total_scheduled > 0,
    )

    weekly_focus_data: dict[str, str] | None = None
    if version and version.stored_file_bytes:
        wf_map = extract_weekly_focus(version.stored_file_bytes, version.source_filename)
        weekly_focus_data = wf_map.get(weekday)

    return DailyScheduleResponse(
        schedule_date=target_date,
        weekday=weekday,
        version=_version_to_response(db, version) if version else None,
        leave_record=LeaveRecordResponse.model_validate(leave_rec) if leave_rec else None,
        weekly_focus=weekly_focus_data,
        progress=progress,
        items=items,
        unscheduled_sessions=[session_serializer(db, us) for us in unscheduled],
        next_activity=next_activity,
    )


def set_leave_day(db: Session, user: User, payload: LeaveRecordCreate) -> LeaveRecordResponse:
    existing = (
        db.query(LeaveRecord)
        .filter(LeaveRecord.user_id == user.id, LeaveRecord.leave_date == payload.leave_date)
        .first()
    )
    now_utc = datetime.now(timezone.utc)
    if existing:
        old_val = {"leave_type": existing.leave_type, "reason": existing.reason}
        existing.leave_type = payload.leave_type
        existing.reason = payload.reason
        existing.updated_at = now_utc
        rec = existing
        record_audit_log(
            db,
            user_id=user.id,
            entity_type="leave_record",
            entity_id=rec.id,
            action="update",
            old_value=old_val,
            new_value={"leave_type": rec.leave_type, "reason": rec.reason},
        )
    else:
        rec = LeaveRecord(
            user_id=user.id,
            leave_date=payload.leave_date,
            leave_type=payload.leave_type,
            reason=payload.reason,
        )
        db.add(rec)
        db.flush()
        record_audit_log(
            db,
            user_id=user.id,
            entity_type="leave_record",
            entity_id=rec.id,
            action="create",
            new_value={"leave_date": payload.leave_date.isoformat(), "leave_type": rec.leave_type, "reason": rec.reason},
        )
    db.commit()
    db.refresh(rec)
    reconcile_missed_tasks_for_date(db, user, payload.leave_date)
    return LeaveRecordResponse.model_validate(rec)


def delete_leave_day(db: Session, user: User, leave_date: date) -> None:
    rec = (
        db.query(LeaveRecord)
        .filter(LeaveRecord.user_id == user.id, LeaveRecord.leave_date == leave_date)
        .first()
    )
    if rec:
        record_audit_log(
            db,
            user_id=user.id,
            entity_type="leave_record",
            entity_id=rec.id,
            action="delete",
            old_value={"leave_date": leave_date.isoformat(), "leave_type": rec.leave_type},
        )
        db.delete(rec)
        db.commit()
    reconcile_missed_tasks_for_date(db, user, leave_date)


def list_leave_records(db: Session, user: User) -> list[LeaveRecordResponse]:
    rows = (
        db.query(LeaveRecord)
        .filter(LeaveRecord.user_id == user.id)
        .order_by(LeaveRecord.leave_date.desc())
        .all()
    )
    return [LeaveRecordResponse.model_validate(r) for r in rows]


def reschedule_activity(
    db: Session,
    user: User,
    activity_id: int,
    payload: RescheduleActivityRequest,
) -> ScheduledActivityResponse:
    act = (
        db.query(ScheduledActivity)
        .filter(ScheduledActivity.id == activity_id, ScheduledActivity.user_id == user.id)
        .first()
    )
    if not act:
        raise ValueError("Scheduled activity not found.")

    new_start = payload.new_start_time or act.start_time
    new_end = payload.new_end_time or act.end_time
    s_min = time_to_minutes(new_start)
    e_min = time_to_minutes(new_end)
    if e_min == s_min:
        raise ValueError("End time cannot equal start time.")
    crosses = e_min < s_min
    dur = (1440 - s_min) + e_min if crosses else (e_min - s_min)

    _upsert_daily_status(
        db,
        user.id,
        act,
        payload.from_date,
        "rescheduled",
        payload.reason or f"Rescheduled to {payload.to_date.isoformat()}",
        auto_detected=False,
    )

    target_ver = get_version_for_date(db, user.id, payload.to_date, user_today=get_user_today(user)) or act.timetable_version
    new_act = ScheduledActivity(
        timetable_version_id=target_ver.id,
        user_id=user.id,
        sheet_name=act.sheet_name,
        schedule_date=payload.to_date,
        day_of_week=payload.to_date.strftime("%A"),
        activity_name=act.activity_name,
        category_id=act.category_id,
        category_name_snapshot=act.category_name_snapshot,
        description=act.description,
        start_time=new_start,
        end_time=new_end,
        crosses_midnight=crosses,
        planned_duration_minutes=dur,
        priority=act.priority,
        expected_output=act.expected_output,
        recurrence_rule="Dated",
        notes=payload.reason or f"Rescheduled from {payload.from_date.isoformat()}",
        active_from=payload.to_date,
        active_until=None,
        is_archived=False,
    )
    db.add(new_act)
    db.flush()
    record_audit_log(
        db,
        user_id=user.id,
        entity_type="scheduled_activity",
        entity_id=act.id,
        action="reschedule",
        old_value={"date": payload.from_date.isoformat(), "start_time": act.start_time, "end_time": act.end_time},
        new_value={"date": payload.to_date.isoformat(), "start_time": new_start, "end_time": new_end, "new_activity_id": new_act.id},
        reason=payload.reason,
    )
    db.commit()
    db.refresh(new_act)
    categories = {c.id: c for c in db.query(Category).filter(Category.user_id == user.id).all()}
    return activity_to_response(new_act, categories)


def set_manual_activity_status(
    db: Session,
    user: User,
    activity_id: int,
    payload: ManualActivityStatusRequest,
) -> dict:
    act = (
        db.query(ScheduledActivity)
        .filter(ScheduledActivity.id == activity_id, ScheduledActivity.user_id == user.id)
        .first()
    )
    if not act:
        raise ValueError("Scheduled activity not found.")

    existing = (
        db.query(DailyActivityStatus)
        .filter(
            DailyActivityStatus.user_id == user.id,
            DailyActivityStatus.activity_id == activity_id,
            DailyActivityStatus.schedule_date == payload.schedule_date,
        )
        .first()
    )
    old_status = existing.status if existing else None
    rec = _upsert_daily_status(
        db,
        user.id,
        act,
        payload.schedule_date,
        payload.status,
        payload.reason or f"Manually set to {payload.status}",
        auto_detected=False,
    )
    db.flush()
    record_audit_log(
        db,
        user_id=user.id,
        entity_type="daily_activity_status",
        entity_id=rec.id,
        action="manual_status_correction",
        old_value={"status": old_status, "date": payload.schedule_date.isoformat()},
        new_value={"status": payload.status, "date": payload.schedule_date.isoformat()},
        reason=payload.reason,
    )
    db.commit()
    return {"status": rec.status, "activity_id": activity_id, "schedule_date": payload.schedule_date.isoformat()}


def get_year_calendar(db: Session, user: User, year: int) -> YearCalendarResponse:
    sync_master_timetable(db, user)
    version = get_active_version(db, user.id)
    if not version:
        return YearCalendarResponse(year=year, version=None, days=[])

    acts = (
        db.query(ScheduledActivity)
        .filter(
            ScheduledActivity.timetable_version_id == version.id,
            ScheduledActivity.user_id == user.id,
            ScheduledActivity.is_archived.is_(False),
        )
        .all()
    )

    dated_map: dict[date, list[ScheduledActivity]] = {}
    recurring_acts: list[ScheduledActivity] = []
    for a in acts:
        if a.schedule_date is not None:
            dated_map.setdefault(a.schedule_date, []).append(a)
        else:
            recurring_acts.append(a)

    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)
    completed_sessions = (
        db.query(TrackingSession.schedule_date)
        .filter(
            TrackingSession.user_id == user.id,
            TrackingSession.schedule_date >= year_start,
            TrackingSession.schedule_date <= year_end,
            TrackingSession.status == "completed",
        )
        .all()
    )
    completed_by_date: dict[date, int] = {}
    for (s_dt,) in completed_sessions:
        completed_by_date[s_dt] = completed_by_date.get(s_dt, 0) + 1

    days: list[YearDaySummary] = []
    cur = year_start
    while cur <= year_end:
        wd = cur.strftime("%A")
        day_acts = list(dated_map.get(cur, []))
        for ra in recurring_acts:
            if _activity_matches_date(ra, cur, wd):
                day_acts.append(ra)
        day_acts.sort(key=lambda x: time_to_minutes(x.start_time))
        days.append(
            YearDaySummary(
                schedule_date=cur,
                activity_count=len(day_acts),
                total_planned_minutes=sum(a.planned_duration_minutes for a in day_acts),
                completed_count=completed_by_date.get(cur, 0),
                sample_titles=[a.activity_name for a in day_acts[:3]],
            )
        )
        cur += timedelta(days=1)

    return YearCalendarResponse(
        year=year,
        version=_version_to_response(db, version),
        days=days,
    )


def get_month_schedule(db: Session, user: User, year: int, month: int, session_serializer) -> list[DailyScheduleResponse]:
    _, num_days = calendar.monthrange(year, month)
    return [
        get_daily_schedule(db, user, date(year, month, d), session_serializer)
        for d in range(1, num_days + 1)
    ]


def select_next_activity(
    items: list[DailyScheduleItemResponse],
    after_activity_id: int | None = None,
) -> DailyScheduleItemResponse | None:
    pending_statuses = {"upcoming", "overdue"}
    if after_activity_id is not None:
        after_idx = next((i for i, item in enumerate(items) if item.activity.id == after_activity_id), -1)
        if after_idx >= 0:
            for item in items[after_idx + 1 :]:
                if item.status in pending_statuses:
                    return item
    for item in items:
        if item.status in pending_statuses:
            return item
    return None


def _ensure_mutable_version(db: Session, user: User, effective_from: date) -> TimetableVersion:
    existing = get_version_for_date(db, user.id, effective_from, user_today=get_user_today(user))
    if existing and existing.effective_from == effective_from:
        return existing
    if existing:
        latest = get_latest_version(db, user.id)
        next_ver = (latest.version_number + 1) if latest else 1
        db.query(TimetableVersion).filter(
            TimetableVersion.user_id == user.id,
            TimetableVersion.is_active.is_(True),
        ).update({"is_active": False})
        new_ver = TimetableVersion(
            user_id=user.id,
            version_number=next_ver,
            timetable_name=existing.timetable_name,
            source_filename=existing.source_filename,
            stored_file_bytes=existing.stored_file_bytes,
            file_hash=existing.file_hash,
            file_size_bytes=existing.file_size_bytes,
            sheet_name=existing.sheet_name,
            sheets_imported=existing.sheets_imported,
            unique_dates_count=existing.unique_dates_count,
            effective_from=effective_from,
            is_active=True,
            notes=f"Branched from v{existing.version_number} effective {effective_from.isoformat()}",
        )
        db.add(new_ver)
        db.flush()
        for act in existing.activities:
            if act.is_archived:
                continue
            db.add(
                ScheduledActivity(
                    timetable_version_id=new_ver.id,
                    user_id=user.id,
                    sheet_name=act.sheet_name,
                    schedule_date=act.schedule_date,
                    day_of_week=act.day_of_week,
                    activity_name=act.activity_name,
                    category_id=act.category_id,
                    category_name_snapshot=act.category_name_snapshot,
                    description=act.description,
                    start_time=act.start_time,
                    end_time=act.end_time,
                    crosses_midnight=act.crosses_midnight,
                    planned_duration_minutes=act.planned_duration_minutes,
                    priority=act.priority,
                    expected_output=act.expected_output,
                    recurrence_rule=act.recurrence_rule,
                    notes=act.notes,
                    active_from=act.schedule_date or effective_from,
                    active_until=act.active_until,
                    is_archived=False,
                )
            )
        db.flush()
        return new_ver

    new_ver = TimetableVersion(
        user_id=user.id,
        version_number=1,
        timetable_name="Master Timetable",
        source_filename="master_timetable.xlsx",
        sheet_name="Timetable",
        sheets_imported='["Timetable"]',
        effective_from=effective_from,
        is_active=True,
        notes="Created manually",
    )
    db.add(new_ver)
    db.flush()
    return new_ver


def create_scheduled_activity(db: Session, user: User, payload: ScheduledActivityCreate) -> ScheduledActivityResponse:
    s_min = time_to_minutes(payload.start_time)
    e_min = time_to_minutes(payload.end_time)
    if e_min == s_min:
        raise ValueError("End time cannot equal start time.")
    crosses = e_min < s_min
    dur = (24 * 60 - s_min) + e_min if crosses else (e_min - s_min)

    eff_date = payload.effective_from or payload.active_from or payload.schedule_date or get_user_today(user)
    version = _ensure_mutable_version(db, user, eff_date)
    cat = resolve_or_create_category(db, user.id, payload.category_name, payload.category_id)

    rec_rule = payload.recurrence_rule
    if payload.schedule_date is not None:
        rec_rule = "Dated"

    act = ScheduledActivity(
        timetable_version_id=version.id,
        user_id=user.id,
        sheet_name=payload.sheet_name or "Timetable",
        schedule_date=payload.schedule_date,
        day_of_week=payload.schedule_date.strftime("%A") if payload.schedule_date else payload.day_of_week,
        activity_name=payload.activity_name.strip(),
        category_id=cat.id,
        category_name_snapshot=cat.name,
        description=payload.description,
        start_time=payload.start_time,
        end_time=payload.end_time,
        crosses_midnight=crosses,
        planned_duration_minutes=dur,
        priority=payload.priority,
        expected_output=payload.expected_output,
        recurrence_rule=rec_rule,
        notes=payload.notes,
        active_from=payload.schedule_date or payload.active_from or eff_date,
        active_until=payload.active_until,
        is_archived=False,
    )
    db.add(act)
    version.last_modified_at = datetime.now(timezone.utc)
    db.flush()
    record_audit_log(
        db,
        user_id=user.id,
        entity_type="scheduled_activity",
        entity_id=act.id,
        action="create",
        new_value={"activity_name": act.activity_name, "start_time": act.start_time, "end_time": act.end_time},
    )
    db.commit()
    db.refresh(act)
    categories = {c.id: c for c in db.query(Category).filter(Category.user_id == user.id).all()}
    return activity_to_response(act, categories)


def update_scheduled_activity(
    db: Session,
    user: User,
    activity_id: int,
    payload: ScheduledActivityUpdate,
) -> ScheduledActivityResponse:
    act = (
        db.query(ScheduledActivity)
        .filter(ScheduledActivity.id == activity_id, ScheduledActivity.user_id == user.id)
        .first()
    )
    if not act:
        raise ValueError("Scheduled activity not found.")

    old_snapshot = {
        "activity_name": act.activity_name,
        "start_time": act.start_time,
        "end_time": act.end_time,
        "day_of_week": act.day_of_week,
        "recurrence_rule": act.recurrence_rule,
    }

    if payload.apply_from and payload.apply_from > get_user_today(user):
        target_ver = _ensure_mutable_version(db, user, payload.apply_from)
        if target_ver.id != act.timetable_version_id:
            match = (
                db.query(ScheduledActivity)
                .filter(
                    ScheduledActivity.timetable_version_id == target_ver.id,
                    ScheduledActivity.activity_name == act.activity_name,
                    ScheduledActivity.start_time == act.start_time,
                    ScheduledActivity.day_of_week == act.day_of_week,
                )
                .first()
            )
            if match:
                act = match

    new_start = payload.start_time or act.start_time
    new_end = payload.end_time or act.end_time
    s_min = time_to_minutes(new_start)
    e_min = time_to_minutes(new_end)
    if e_min == s_min:
        raise ValueError("End time cannot equal start time.")
    crosses = e_min < s_min
    dur = (24 * 60 - s_min) + e_min if crosses else (e_min - s_min)

    if payload.category_id is not None or payload.category_name is not None:
        cat = resolve_or_create_category(db, user.id, payload.category_name, payload.category_id)
        act.category_id = cat.id
        act.category_name_snapshot = cat.name

    for field in (
        "schedule_date",
        "day_of_week",
        "activity_name",
        "description",
        "priority",
        "expected_output",
        "recurrence_rule",
        "notes",
        "active_from",
        "active_until",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(act, field, val)

    act.start_time = new_start
    act.end_time = new_end
    act.crosses_midnight = crosses
    act.planned_duration_minutes = dur

    ver = db.query(TimetableVersion).filter(TimetableVersion.id == act.timetable_version_id).first()
    if ver:
        ver.last_modified_at = datetime.now(timezone.utc)

    record_audit_log(
        db,
        user_id=user.id,
        entity_type="scheduled_activity",
        entity_id=act.id,
        action="update",
        old_value=old_snapshot,
        new_value={
            "activity_name": act.activity_name,
            "start_time": act.start_time,
            "end_time": act.end_time,
            "day_of_week": act.day_of_week,
            "recurrence_rule": act.recurrence_rule,
        },
    )
    db.commit()
    db.refresh(act)
    categories = {c.id: c for c in db.query(Category).filter(Category.user_id == user.id).all()}
    return activity_to_response(act, categories)


def archive_scheduled_activity(db: Session, user: User, activity_id: int, apply_from: date | None = None) -> None:
    act = (
        db.query(ScheduledActivity)
        .filter(ScheduledActivity.id == activity_id, ScheduledActivity.user_id == user.id)
        .first()
    )
    if not act:
        raise ValueError("Scheduled activity not found.")

    if apply_from and apply_from > get_user_today(user):
        target_ver = _ensure_mutable_version(db, user, apply_from)
        if target_ver.id != act.timetable_version_id:
            match = (
                db.query(ScheduledActivity)
                .filter(
                    ScheduledActivity.timetable_version_id == target_ver.id,
                    ScheduledActivity.activity_name == act.activity_name,
                    ScheduledActivity.start_time == act.start_time,
                    ScheduledActivity.day_of_week == act.day_of_week,
                )
                .first()
            )
            if match:
                act = match

    act.is_archived = True
    record_audit_log(
        db,
        user_id=user.id,
        entity_type="scheduled_activity",
        entity_id=act.id,
        action="archive",
        old_value={"activity_name": act.activity_name, "is_archived": False},
        new_value={"is_archived": True},
    )
    db.commit()
