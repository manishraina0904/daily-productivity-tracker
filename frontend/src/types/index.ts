export interface NotificationPreferences {
  browser_enabled?: boolean;
  task_starting_soon?: boolean;
  task_start_time?: boolean;
  duration_exceeded?: boolean;
  break_reminders?: boolean;
  daily_review_reminder?: boolean;
  soon_minutes?: number;
  daily_review_time?: string;
}

export interface User {
  id: number;
  name: string;
  email: string;
  timezone: string;
  notification_preferences: NotificationPreferences;
  created_at: string;
}

export interface Category {
  id: number;
  name: string;
  color: string;
  is_break: boolean;
  sort_order: number;
}

export interface TimetableVersion {
  id: number
  version_number: number
  timetable_name: string
  source_filename: string
  has_stored_file: boolean
  file_hash: string | null
  file_size_bytes: number
  sheet_name: string
  sheets_imported: string[]
  unique_dates_count: number
  uploaded_at: string
  last_modified_at: string
  effective_from: string
  is_active: boolean
  notes: string | null
  activity_count: number
}

export interface MasterSyncResult {
  synced: boolean
  reason: string
  version: TimetableVersion | null
  warnings: string[]
}

export interface LeaveRecord {
  id: number
  leave_date: string
  leave_type: 'leave' | 'holiday'
  reason: string | null
  created_at: string
  updated_at: string
}

export interface ScheduledActivity {
  id: number
  timetable_version_id: number
  sheet_name: string
  schedule_date: string | null
  day_of_week: string
  activity_name: string;
  category_id: number | null;
  category_name_snapshot: string;
  category_color: string;
  is_break: boolean;
  description: string | null;
  start_time: string;
  end_time: string;
  crosses_midnight: boolean;
  planned_duration_minutes: number;
  priority: 'High' | 'Medium' | 'Low';
  expected_output: string | null;
  recurrence_rule: 'Dated' | 'Daily' | 'Weekly' | 'Once';
  notes: string | null;
  active_from: string;
  active_until: string | null;
}

export interface YearDaySummary {
  schedule_date: string
  activity_count: number
  total_planned_minutes: number
  completed_count: number
  sample_titles: string[]
}

export interface YearCalendarResponse {
  year: number
  version: TimetableVersion | null
  days: YearDaySummary[]
}

export type ActivityVisualStatus =
  | 'completed'
  | 'partially_completed'
  | 'in_progress'
  | 'paused'
  | 'awaiting_report'
  | 'upcoming'
  | 'overdue'
  | 'missed'
  | 'skipped'
  | 'leave_exempt'
  | 'rescheduled'

export interface DailyScheduleItem {
  activity: ScheduledActivity;
  schedule_date: string;
  status: ActivityVisualStatus;
  tracked_seconds: number;
  paused_seconds: number;
  completion_percentage: number;
  latest_session_id: number | null;
  has_report: boolean;
  report_id: number | null;
  status_reason?: string | null;
  auto_detected?: boolean;
}

export interface DailyProgressSummary {
  schedule_date: string;
  total_scheduled: number;
  completed_count: number;
  partially_completed_count: number;
  in_progress_count: number;
  pending_count: number;
  skipped_count: number;
  overdue_count: number;
  missed_count: number;
  leave_exempt_count: number;
  is_leave_day: boolean;
  leave_type: string | null;
  leave_reason: string | null;
  total_planned_minutes: number;
  effective_planned_minutes: number;
  total_tracked_active_seconds: number;
  productive_active_seconds: number;
  break_active_seconds: number;
  total_paused_seconds: number;
  scheduled_completion_ratio: number;
  has_timetable: boolean;
}

export interface SessionEvent {
  id: number;
  event_type: string;
  event_timestamp: string;
  notes: string | null;
}

export interface CompletionReport {
  id: number;
  session_id: number;
  accomplished: string;
  specific_work: string | null;
  deliverables: string | null;
  problems: string | null;
  completion_status: 'Fully completed' | 'Partially completed' | 'Not completed' | 'Blocked';
  remaining_work: string | null;
  next_session_plan: string | null;
  productivity_rating: number;
  distractions: 'No distractions' | 'Phone usage' | 'Social media' | 'Unplanned interruptions' | 'Other';
  additional_notes: string | null;
  submitted_at: string;
  updated_at: string;
}

export interface TrackingSession {
  id: number;
  activity_id: number | null;
  schedule_date: string;
  activity_title: string;
  category_id: number | null;
  category_name: string;
  category_color: string;
  planned_start_time: string | null;
  planned_end_time: string | null;
  planned_duration_minutes: number | null;
  is_unscheduled: boolean;
  is_break: boolean;
  started_at: string;
  last_resumed_at: string | null;
  ended_at: string | null;
  status: 'running' | 'paused' | 'awaiting_report' | 'completed' | 'discarded';
  accumulated_active_seconds: number;
  total_paused_seconds: number;
  pause_count: number;
  current_elapsed_seconds: number;
  server_now: string;
  events: SessionEvent[];
  completion_report: CompletionReport | null;
}

export interface DailyScheduleResponse {
  schedule_date: string;
  weekday: string;
  version: TimetableVersion | null;
  leave_record: LeaveRecord | null;
  weekly_focus?: {
    interview_prep_focus?: string;
    project_focus?: string;
  } | null;
  progress: DailyProgressSummary;
  items: DailyScheduleItem[];
  unscheduled_sessions: TrackingSession[];
  next_activity: DailyScheduleItem | null;
}

export interface SubmitReportResult {
  session: TrackingSession;
  report: CompletionReport;
  next_activity: DailyScheduleItem | null;
  all_tasks_finished_today: boolean;
}

export interface SheetInspectionSummary {
  sheet_name: string
  detected_header_row: number
  columns: string[]
  suggested_mapping: Record<string, string | null>
  total_rows: number
  is_empty: boolean
}

export interface ExcelInspectResponse {
  upload_token: string | null
  filename: string
  sheets: string[]
  selected_sheet: string
  detected_header_row: number
  columns: string[]
  suggested_mapping: Record<string, string | null>
  sample_rows: Record<string, unknown>[]
  total_rows: number
  sheet_summaries: SheetInspectionSummary[]
}

export interface ParsedActivityRow {
  row_index: number
  sheet_name: string
  schedule_date: string | null
  day_of_week: string
  start_time: string
  end_time: string
  crosses_midnight: boolean
  planned_duration_minutes: number
  activity_name: string
  category: string
  description: string
  priority: string
  expected_output: string
  recurrence_rule: string
  notes: string
  warnings: string[]
  errors: string[]
}

export interface TimetableComparisonSummary {
  has_existing_active: boolean
  existing_version_number: number | null
  existing_filename: string | null
  existing_activity_count: number
  existing_unique_dates_count: number
  existing_sheets_count: number
  new_activity_count: number
  new_unique_dates_count: number
  new_sheets_count: number
  added_dates_count: number
  removed_dates_count: number
  overlapping_dates_count: number
}

export interface ExcelPreviewResponse {
  rows: ParsedActivityRow[]
  valid_count: number
  error_count: number
  warning_count: number
  sheets_processed: string[]
  unique_dates_count: number
  date_range_start: string | null
  date_range_end: string | null
  global_warnings: string[]
  comparison: TimetableComparisonSummary | null
}

export interface AnalyticsResponse {
  range: {
    start_date: string;
    end_date: string;
    total_days: number;
    working_days: number;
    active_tracking_days: number;
  };
  summary: {
    total_planned_hours: number;
    effective_planned_hours: number;
    total_tracked_active_hours: number;
    total_productive_hours: number;
    total_break_hours: number;
    total_paused_hours: number;
    total_untracked_scheduled_hours: number;
    total_scheduled_tasks: number;
    total_completed_tasks: number;
    total_partially_completed_tasks: number;
    total_missed_tasks: number;
    total_leave_exempt_tasks: number;
    total_incomplete_tasks: number;
    total_leave_days: number;
    total_holiday_days: number;
    scheduled_task_completion_rate: number;
    productivity_percentage: number;
    tracking_consistency_rate: number;
    average_self_rating: number | null;
    learning_hours: number;
    project_hours: number;
    job_search_hours: number;
    most_productive_day: { date: string; productive_hours: number } | null;
    most_time_consuming_category: { category: string; active_hours: number } | null;
  };
  daily_series: Array<{
    date: string;
    weekday: string;
    planned_hours: number;
    effective_planned_hours: number;
    tracked_active_hours: number;
    productive_hours: number;
    break_hours: number;
    paused_hours: number;
    untracked_scheduled_hours: number;
    scheduled_tasks: number;
    completed_tasks: number;
    partially_completed_tasks: number;
    missed_tasks: number;
    leave_exempt_tasks: number;
    is_leave_day: boolean;
    leave_type: string | null;
    completion_rate: number;
  }>;
  weekly_series: Array<{
    week: string;
    planned_hours: number;
    effective_planned_hours: number;
    tracked_active_hours: number;
    productive_hours: number;
    break_hours: number;
    paused_hours: number;
    scheduled_tasks: number;
    completed_tasks: number;
    partially_completed_tasks: number;
    missed_tasks: number;
    leave_days: number;
  }>;
  monthly_series: Array<{
    month: string;
    planned_hours: number;
    effective_planned_hours: number;
    tracked_active_hours: number;
    productive_hours: number;
    break_hours: number;
    paused_hours: number;
    scheduled_tasks: number;
    completed_tasks: number;
    partially_completed_tasks: number;
    missed_tasks: number;
    leave_days: number;
  }>;
  task_wise_performance: Array<{
    activity_name: string;
    category: string;
    occurrences: number;
    completed: number;
    partially_completed: number;
    missed: number;
    leave_exempt: number;
    planned_minutes: number;
    tracked_minutes: number;
  }>;
  category_distribution: Array<{
    category: string;
    color: string;
    is_break: boolean;
    active_seconds: number;
    active_hours: number;
    paused_seconds: number;
    session_count: number;
    percentage_of_tracked: number;
  }>;
}

export interface DailyReview {
  id: number;
  review_date: string;
  achievements: string | null;
  completed_activities_summary: string | null;
  missed_tasks: string | null;
  lessons: string | null;
  built_summary: string | null;
  job_applications_count: number;
  hr_emails_count: number;
  blockers: string | null;
  distractions_summary: string | null;
  tomorrow_priorities: string | null;
  structured_summary: {
    review_date: string;
    total_planned_minutes: number;
    total_tracked_active_minutes: number;
    total_paused_minutes: number;
    completed_count: number;
    total_scheduled: number;
    completed_work: Array<{ activity: string; category: string; planned_minutes: number; tracked_minutes: number }>;
    incomplete_work: Array<{ activity: string; category: string; status: string; planned_minutes: number }>;
    category_breakdown: Array<{ category: string; minutes: number; hours: number }>;
    deliverables_recorded: string[];
    problems_recorded: string[];
    carry_forward_tasks: string[];
    recommended_next_steps: string[];
  };
  created_at: string;
  updated_at: string;
}

export interface AuditLog {
  id: number;
  entity_type: string;
  entity_id: number;
  action: string;
  old_value: string | null;
  new_value: string | null;
  reason: string | null;
  created_at: string;
}
