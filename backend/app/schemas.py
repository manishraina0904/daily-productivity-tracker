from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# --- Auth & User ---
class UserRegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    timezone: str = Field(default="UTC", max_length=64)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    timezone: str | None = Field(default=None, max_length=64)
    notification_preferences: dict[str, Any] | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    timezone: str
    notification_preferences: dict[str, Any]
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Categories ---
class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    color: str = Field(default="#6366f1", max_length=20)
    is_break: bool = False


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    color: str | None = Field(default=None, max_length=20)
    is_break: bool | None = None
    sort_order: int | None = None


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    color: str
    is_break: bool
    sort_order: int


class ParsedActivityRow(BaseModel):
    row_index: int
    sheet_name: str = "Timetable"
    schedule_date: date | None = None
    day_of_week: str
    start_time: str
    end_time: str
    crosses_midnight: bool = False
    planned_duration_minutes: int
    activity_name: str
    category: str
    description: str = ""
    priority: str = "Medium"
    expected_output: str = ""
    recurrence_rule: str = "Daily"
    notes: str = ""
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class ExcelPreviewResponse(BaseModel):
    rows: list[ParsedActivityRow]
    valid_count: int
    error_count: int
    warning_count: int
    sheets_processed: list[str] = Field(default_factory=list)
    unique_dates_count: int = 0
    date_range_start: date | None = None
    date_range_end: date | None = None
    global_warnings: list[str] = Field(default_factory=list)


class MasterSyncResultResponse(BaseModel):
    synced: bool
    reason: str
    version: "TimetableVersionResponse | None" = None
    warnings: list[str] = Field(default_factory=list)


class LeaveRecordCreate(BaseModel):
    leave_date: date
    leave_type: Literal["leave", "holiday"] = "leave"
    reason: str | None = Field(default=None, max_length=500)


class LeaveRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    leave_date: date
    leave_type: str
    reason: str | None
    created_at: datetime
    updated_at: datetime


class RescheduleActivityRequest(BaseModel):
    from_date: date
    to_date: date
    new_start_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    new_end_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    reason: str | None = Field(default=None, max_length=500)


class ManualActivityStatusRequest(BaseModel):
    schedule_date: date
    status: Literal["completed", "partially_completed", "missed", "skipped", "leave_exempt"]
    reason: str | None = Field(default=None, max_length=500)


# --- Timetable & Scheduled Activities ---
class ScheduledActivityBase(BaseModel):
    sheet_name: str = "Timetable"
    schedule_date: date | None = None
    day_of_week: str = Field(min_length=1, max_length=20)
    activity_name: str = Field(min_length=1, max_length=200)
    category_id: int | None = None
    category_name: str | None = None
    description: str | None = None
    start_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    crosses_midnight: bool = False
    priority: Literal["High", "Medium", "Low"] = "Medium"
    expected_output: str | None = None
    recurrence_rule: Literal["Dated", "Daily", "Weekly", "Once"] = "Daily"
    notes: str | None = None
    active_from: date | None = None
    active_until: date | None = None


class ScheduledActivityCreate(ScheduledActivityBase):
    effective_from: date | None = None


class ScheduledActivityUpdate(BaseModel):
    schedule_date: date | None = None
    day_of_week: str | None = None
    activity_name: str | None = None
    category_id: int | None = None
    category_name: str | None = None
    description: str | None = None
    start_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    end_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    priority: Literal["High", "Medium", "Low"] | None = None
    expected_output: str | None = None
    recurrence_rule: Literal["Dated", "Daily", "Weekly", "Once"] | None = None
    notes: str | None = None
    active_from: date | None = None
    active_until: date | None = None
    apply_from: date | None = None


class ScheduledActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timetable_version_id: int
    sheet_name: str = "Timetable"
    schedule_date: date | None = None
    day_of_week: str
    activity_name: str
    category_id: int | None
    category_name_snapshot: str
    category_color: str = "#6366f1"
    is_break: bool = False
    description: str | None
    start_time: str
    end_time: str
    crosses_midnight: bool = False
    planned_duration_minutes: int
    priority: str
    expected_output: str | None
    recurrence_rule: str
    notes: str | None
    active_from: date
    active_until: date | None


class TimetableVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version_number: int
    timetable_name: str
    source_filename: str
    has_stored_file: bool = False
    file_hash: str | None = None
    file_size_bytes: int = 0
    sheet_name: str
    sheets_imported: list[str] = Field(default_factory=list)
    unique_dates_count: int = 0
    uploaded_at: datetime
    last_modified_at: datetime
    effective_from: date
    is_active: bool
    notes: str | None
    activity_count: int = 0


class YearDaySummary(BaseModel):
    schedule_date: date
    activity_count: int
    total_planned_minutes: int
    completed_count: int = 0
    sample_titles: list[str] = Field(default_factory=list)


class YearCalendarResponse(BaseModel):
    year: int
    version: TimetableVersionResponse | None
    days: list[YearDaySummary]


class DailyScheduleItemResponse(BaseModel):
    activity: ScheduledActivityResponse
    schedule_date: date
    status: str  # completed, partially_completed, in_progress, paused, awaiting_report, upcoming, overdue, missed, skipped, leave_exempt, rescheduled
    tracked_seconds: int
    paused_seconds: int
    completion_percentage: float
    latest_session_id: int | None = None
    has_report: bool = False
    report_id: int | None = None
    status_reason: str | None = None
    auto_detected: bool = False


class DailyProgressSummary(BaseModel):
    schedule_date: date
    total_scheduled: int
    completed_count: int
    partially_completed_count: int = 0
    in_progress_count: int
    pending_count: int
    skipped_count: int
    overdue_count: int
    missed_count: int = 0
    leave_exempt_count: int = 0
    is_leave_day: bool = False
    leave_type: str | None = None
    leave_reason: str | None = None
    total_planned_minutes: int
    effective_planned_minutes: int = 0
    total_tracked_active_seconds: int
    productive_active_seconds: int = 0
    break_active_seconds: int = 0
    total_paused_seconds: int
    scheduled_completion_ratio: float
    has_timetable: bool


class DailyScheduleResponse(BaseModel):
    schedule_date: date
    weekday: str
    version: TimetableVersionResponse | None
    leave_record: LeaveRecordResponse | None = None
    weekly_focus: dict[str, str] | None = None
    progress: DailyProgressSummary
    items: list[DailyScheduleItemResponse]
    unscheduled_sessions: list["TrackingSessionResponse"]
    next_activity: DailyScheduleItemResponse | None


# --- Tracking Sessions ---
class StartSessionRequest(BaseModel):
    activity_id: int | None = None
    schedule_date: date | None = None
    activity_title: str | None = Field(default=None, max_length=200)
    category_id: int | None = None
    category_name: str | None = None
    is_break: bool = False
    client_session_uuid: str | None = None
    client_timestamp: datetime | None = None


class SessionActionRequest(BaseModel):
    client_timestamp: datetime | None = None
    notes: str | None = None


class ManualSessionAdjustmentRequest(BaseModel):
    adjusted_active_seconds: int = Field(ge=0)
    reason: str = Field(min_length=3, max_length=500)


class OfflineSyncEvent(BaseModel):
    action: Literal["start", "pause", "resume", "stop", "discard"]
    client_session_uuid: str
    timestamp: datetime
    activity_id: int | None = None
    schedule_date: date | None = None
    activity_title: str | None = None
    category_id: int | None = None
    is_break: bool = False
    notes: str | None = None


class OfflineSyncBatchRequest(BaseModel):
    events: list[OfflineSyncEvent]


class SessionEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    event_timestamp: datetime
    notes: str | None


class CompletionReportBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    completion_status: str
    productivity_rating: int
    accomplished: str
    submitted_at: datetime


class TrackingSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timetable_version_id: int | None = None
    activity_id: int | None
    schedule_date: date
    activity_title: str
    category_id: int | None
    category_name: str
    category_color: str = "#6366f1"
    planned_start_time: str | None
    planned_end_time: str | None
    planned_duration_minutes: int | None
    is_unscheduled: bool
    is_break: bool
    started_at: datetime
    last_resumed_at: datetime | None
    ended_at: datetime | None
    status: str
    accumulated_active_seconds: int
    total_paused_seconds: int
    pause_count: int
    current_elapsed_seconds: int
    server_now: datetime
    events: list[SessionEventResponse] = Field(default_factory=list)
    completion_report: "CompletionReportResponse | None" = None


# --- Completion Reports ---
class CompletionReportCreate(BaseModel):
    accomplished: str = Field(min_length=1)
    specific_work: str | None = None
    deliverables: str | None = None
    problems: str | None = None
    completion_status: Literal["Fully completed", "Partially completed", "Not completed", "Blocked"]
    remaining_work: str | None = None
    next_session_plan: str | None = None
    productivity_rating: int = Field(ge=1, le=5)
    distractions: Literal["No distractions", "Phone usage", "Social media", "Unplanned interruptions", "Other"] = "No distractions"
    additional_notes: str | None = None


class CompletionReportUpdate(BaseModel):
    accomplished: str | None = None
    specific_work: str | None = None
    deliverables: str | None = None
    problems: str | None = None
    completion_status: Literal["Fully completed", "Partially completed", "Not completed", "Blocked"] | None = None
    remaining_work: str | None = None
    next_session_plan: str | None = None
    productivity_rating: int | None = Field(default=None, ge=1, le=5)
    distractions: Literal["No distractions", "Phone usage", "Social media", "Unplanned interruptions", "Other"] | None = None
    additional_notes: str | None = None
    edit_reason: str = Field(default="Updated completion report", min_length=1, max_length=500)


class CompletionReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    accomplished: str
    specific_work: str | None
    deliverables: str | None
    problems: str | None
    completion_status: str
    remaining_work: str | None
    next_session_plan: str | None
    productivity_rating: int
    distractions: str
    additional_notes: str | None
    submitted_at: datetime
    updated_at: datetime


class SubmitReportResult(BaseModel):
    session: TrackingSessionResponse
    report: CompletionReportResponse
    next_activity: DailyScheduleItemResponse | None
    all_tasks_finished_today: bool


# --- Daily Reviews ---
class DailyReviewUpsert(BaseModel):
    review_date: date
    achievements: str | None = None
    completed_activities_summary: str | None = None
    missed_tasks: str | None = None
    lessons: str | None = None
    built_summary: str | None = None
    job_applications_count: int = Field(default=0, ge=0)
    hr_emails_count: int = Field(default=0, ge=0)
    blockers: str | None = None
    distractions_summary: str | None = None
    tomorrow_priorities: str | None = None


class DailyReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    review_date: date
    achievements: str | None
    completed_activities_summary: str | None
    missed_tasks: str | None
    lessons: str | None
    built_summary: str | None
    job_applications_count: int
    hr_emails_count: int
    blockers: str | None
    distractions_summary: str | None
    tomorrow_priorities: str | None
    structured_summary: dict[str, Any]
    created_at: datetime
    updated_at: datetime


# --- Audit Logs ---
class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_type: str
    entity_id: int
    action: str
    old_value: str | None
    new_value: str | None
    reason: str | None
    created_at: datetime


DailyScheduleResponse.model_rebuild()
TrackingSessionResponse.model_rebuild()
