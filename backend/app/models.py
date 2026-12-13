from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    notification_preferences: Mapped[str] = mapped_column(
        Text,
        default='{"browser_enabled":false,"task_starting_soon":true,"task_start_time":true,"duration_exceeded":true,"break_reminders":true,"daily_review_reminder":true,"soon_minutes":5,"daily_review_time":"22:00"}',
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    categories: Mapped[list["Category"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    timetable_versions: Mapped[list["TimetableVersion"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    sessions: Mapped[list["TrackingSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_category_user_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    color: Mapped[str] = mapped_column(String(20), default="#6366f1", nullable=False)
    is_break: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship(back_populates="categories")
    activities: Mapped[list["ScheduledActivity"]] = relationship(back_populates="category")


class TimetableVersion(Base):
    __tablename__ = "timetable_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    timetable_name: Mapped[str] = mapped_column(String(200), default="Active Timetable", nullable=False)
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    stored_file_bytes: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    file_hash: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sheet_name: Mapped[str] = mapped_column(String(120), default="Timetable", nullable=False)
    sheets_imported: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    unique_dates_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_modified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="timetable_versions")
    activities: Mapped[list["ScheduledActivity"]] = relationship(
        back_populates="timetable_version",
        cascade="all, delete-orphan",
    )


class ScheduledActivity(Base):
    __tablename__ = "scheduled_activities"
    __table_args__ = (
        Index("ix_sched_user_ver_day", "user_id", "timetable_version_id", "day_of_week"),
        Index("ix_sched_user_ver_date", "user_id", "timetable_version_id", "schedule_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    timetable_version_id: Mapped[int] = mapped_column(
        ForeignKey("timetable_versions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    sheet_name: Mapped[str] = mapped_column(String(120), default="Timetable", nullable=False)
    schedule_date: Mapped[date | None] = mapped_column(Date, index=True, nullable=True)
    day_of_week: Mapped[str] = mapped_column(String(20), nullable=False)  # Monday..Sunday or Daily
    activity_name: Mapped[str] = mapped_column(String(200), nullable=False)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True)
    category_name_snapshot: Mapped[str] = mapped_column(String(100), default="General", nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_time: Mapped[str] = mapped_column(String(5), nullable=False)  # HH:MM
    end_time: Mapped[str] = mapped_column(String(5), nullable=False)    # HH:MM
    crosses_midnight: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    planned_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="Medium", nullable=False)  # High, Medium, Low
    expected_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    recurrence_rule: Mapped[str] = mapped_column(String(20), default="Daily", nullable=False)  # Dated, Daily, Weekly, Once
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    active_from: Mapped[date] = mapped_column(Date, nullable=False)
    active_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    timetable_version: Mapped["TimetableVersion"] = relationship(back_populates="activities")
    category: Mapped["Category | None"] = relationship(back_populates="activities")
    sessions: Mapped[list["TrackingSession"]] = relationship(back_populates="activity")


class DailyActivityStatus(Base):
    __tablename__ = "daily_activity_statuses"
    __table_args__ = (
        UniqueConstraint("user_id", "activity_id", "schedule_date", name="uq_daily_activity_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    timetable_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("timetable_versions.id", ondelete="SET NULL"), nullable=True
    )
    activity_id: Mapped[int | None] = mapped_column(
        ForeignKey("scheduled_activities.id", ondelete="SET NULL"), index=True, nullable=True
    )
    schedule_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # skipped, missed, leave_exempt, rescheduled, partially_completed, completed
    activity_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    category_name_snapshot: Mapped[str | None] = mapped_column(String(100), nullable=True)
    start_time_snapshot: Mapped[str | None] = mapped_column(String(5), nullable=True)
    end_time_snapshot: Mapped[str | None] = mapped_column(String(5), nullable=True)
    planned_duration_minutes_snapshot: Mapped[int | None] = mapped_column(Integer, nullable=True)
    auto_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class LeaveRecord(Base):
    __tablename__ = "leave_records"
    __table_args__ = (
        UniqueConstraint("user_id", "leave_date", name="uq_leave_user_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    leave_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    leave_type: Mapped[str] = mapped_column(String(20), default="leave", nullable=False)  # leave | holiday
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class TrackingSession(Base):
    __tablename__ = "tracking_sessions"
    __table_args__ = (
        Index("ix_session_user_status", "user_id", "status"),
        Index("ix_session_user_date", "user_id", "schedule_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    timetable_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("timetable_versions.id", ondelete="SET NULL"), index=True, nullable=True
    )
    activity_id: Mapped[int | None] = mapped_column(
        ForeignKey("scheduled_activities.id", ondelete="SET NULL"), index=True, nullable=True
    )
    schedule_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    activity_title: Mapped[str] = mapped_column(String(200), nullable=False)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True)
    category_name: Mapped[str] = mapped_column(String(100), default="General", nullable=False)
    planned_start_time: Mapped[str | None] = mapped_column(String(5), nullable=True)
    planned_end_time: Mapped[str | None] = mapped_column(String(5), nullable=True)
    planned_duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_unscheduled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_break: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_resumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), default="running", nullable=False
    )  # running, paused, awaiting_report, completed, discarded
    accumulated_active_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_paused_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pause_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    client_session_uuid: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship(back_populates="sessions")
    activity: Mapped["ScheduledActivity | None"] = relationship(back_populates="sessions")
    events: Mapped[list["SessionEvent"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="SessionEvent.event_timestamp",
    )
    completion_report: Mapped["CompletionReport | None"] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        uselist=False,
    )


class SessionEvent(Base):
    __tablename__ = "session_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("tracking_sessions.id", ondelete="CASCADE"), index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)  # start, pause, resume, stop, cancel_stop, discard, manual_adjust, complete
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    session: Mapped["TrackingSession"] = relationship(back_populates="events")


class CompletionReport(Base):
    __tablename__ = "completion_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("tracking_sessions.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    accomplished: Mapped[str] = mapped_column(Text, nullable=False)
    specific_work: Mapped[str | None] = mapped_column(Text, nullable=True)
    deliverables: Mapped[str | None] = mapped_column(Text, nullable=True)
    problems: Mapped[str | None] = mapped_column(Text, nullable=True)
    completion_status: Mapped[str] = mapped_column(String(40), nullable=False)  # Fully completed, Partially completed, Not completed, Blocked
    remaining_work: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_session_plan: Mapped[str | None] = mapped_column(Text, nullable=True)
    productivity_rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..5
    distractions: Mapped[str] = mapped_column(String(60), default="No distractions", nullable=False)
    additional_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    session: Mapped["TrackingSession"] = relationship(back_populates="completion_report")


class DailyReview(Base):
    __tablename__ = "daily_reviews"
    __table_args__ = (UniqueConstraint("user_id", "review_date", name="uq_daily_review_user_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    review_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    achievements: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_activities_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    missed_tasks: Mapped[str | None] = mapped_column(Text, nullable=True)
    lessons: Mapped[str | None] = mapped_column(Text, nullable=True)
    built_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    job_applications_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    hr_emails_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    blockers: Mapped[str | None] = mapped_column(Text, nullable=True)
    distractions_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    tomorrow_priorities: Mapped[str | None] = mapped_column(Text, nullable=True)
    structured_summary_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_user_entity", "user_id", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
