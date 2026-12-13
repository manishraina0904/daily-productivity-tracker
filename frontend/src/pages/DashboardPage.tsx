import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  Calendar,
  CalendarOff,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Edit3,
  FileText,
  Play,
  RefreshCw,
  SkipForward,
} from 'lucide-react'
import { LiveStopwatchCard } from '@/components/stopwatch/LiveStopwatchCard'
import { LeaveDayModal, ManualStatusModal, RescheduleModal } from '@/components/timetable/TaskActionsModals'
import { Badge, Button, Card, Input, StatusBadge } from '@/components/ui/primitives'
import {
  formatClockInTimezone,
  formatDateInTimezone,
  formatHMS,
  formatMinutesHuman,
  formatSecondsHuman,
  getGreeting,
  todayISOInTimezone,
} from '@/lib/time'
import { useAuthStore } from '@/store/authStore'
import { useTimerStore } from '@/store/timerStore'
import type { DailyScheduleItem } from '@/types'

function addDaysISO(iso: string, delta: number): string {
  const d = new Date(`${iso}T00:00:00`)
  d.setDate(d.getDate() + delta)
  return d.toISOString().slice(0, 10)
}

export function DashboardPage() {
  const navigate = useNavigate()
  const user = useAuthStore((s) => s.user)
  const {
    activeSession,
    todaySchedule,
    selectedDashboardDate,
    setSelectedDashboardDate,
    refreshAll,
    syncMasterExcel,
    startSession,
    skipActivity,
  } = useTimerStore()

  const [clockNow, setClockNow] = useState(new Date())
  const [leaveOpen, setLeaveOpen] = useState(false)
  const [rescheduleItem, setRescheduleItem] = useState<DailyScheduleItem | null>(null)
  const [statusItem, setStatusItem] = useState<DailyScheduleItem | null>(null)

  const todayIso = todayISOInTimezone(user?.timezone)
  const activeDate = selectedDashboardDate || todaySchedule?.schedule_date || todayIso

  useEffect(() => {
    const id = setInterval(() => setClockNow(new Date()), 1000)
    return () => clearInterval(id)
  }, [])

  const changeDate = async (nextIso: string) => {
    setSelectedDashboardDate(nextIso)
    await refreshAll(nextIso)
  }

  const progress = todaySchedule?.progress
  const nextAct = todaySchedule?.next_activity ?? null

  return (
    <div className="space-y-6">
      {/* Greeting & Live Digital Clock + Date Navigation */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white tracking-tight">
            {getGreeting(user?.timezone)}, {user?.name || 'there'}
          </h1>
          <p className="text-sm text-slate-500 dark:text-zinc-400 mt-0.5 flex items-center gap-2">
            <Calendar className="h-4 w-4 text-teal-600 dark:text-indigo-400" />
            {formatDateInTimezone(clockNow, user?.timezone)}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1 rounded-xl bg-slate-100 dark:bg-[#0f1219] border border-slate-200 dark:border-white/[0.08] p-1">
            <Button size="sm" variant="ghost" onClick={() => changeDate(addDaysISO(activeDate, -1))} title="Previous day">
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <Input
              type="date"
              value={activeDate}
              onChange={(e) => e.target.value && changeDate(e.target.value)}
              className="w-36 border-0 bg-transparent py-1 px-2 text-xs"
            />
            <Button size="sm" variant="ghost" onClick={() => changeDate(addDaysISO(activeDate, 1))} title="Next day">
              <ChevronRight className="h-4 w-4" />
            </Button>
            {activeDate !== todayIso && (
              <Button size="sm" variant="secondary" onClick={() => changeDate(todayIso)}>
                Today
              </Button>
            )}
          </div>

          <div className="glass-card rounded-2xl px-4 py-2 text-right">
            <div className="font-mono text-lg sm:text-xl font-bold text-slate-900 dark:text-white tabular-nums">
              {formatClockInTimezone(clockNow, user?.timezone)}
            </div>
            <div className="text-[11px] text-slate-500 dark:text-zinc-400">{user?.timezone || 'UTC'}</div>
          </div>

          <Button variant="outline" onClick={() => setLeaveOpen(true)}>
            <CalendarOff className="h-4 w-4" />
            <span className="hidden sm:inline">{progress?.is_leave_day ? 'Edit Leave' : 'Mark Leave'}</span>
          </Button>
          <Button variant="secondary" onClick={() => syncMasterExcel(false)} title="Sync from master_timetable.xlsx">
            <RefreshCw className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Leave / Holiday Banner */}
      {progress?.is_leave_day && (
        <Card className="border-indigo-500/40 bg-indigo-50/80 dark:bg-indigo-950/25 py-3.5 px-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <CalendarOff className="h-5 w-5 text-teal-700 dark:text-indigo-300 shrink-0" />
            <div>
              <div className="text-sm font-semibold text-indigo-900 dark:text-indigo-100">
                {activeDate} is marked as {progress.leave_type === 'holiday' ? 'Holiday' : 'Personal Leave'}
              </div>
              <div className="text-xs text-indigo-700/90 dark:text-indigo-300/80">
                {progress.leave_reason || 'Scheduled tasks are marked leave-exempt and excluded from productive totals.'}
              </div>
            </div>
          </div>
          <Button size="sm" variant="outline" onClick={() => setLeaveOpen(true)}>
            Manage Leave
          </Button>
        </Card>
      )}

      {/* Weekly Focus Banner (from Excel 'Weekly focus' tab) */}
      {todaySchedule?.weekly_focus && (
        <Card className="py-3 px-5 border-teal-200 dark:border-amber-400/20 [html[data-theme='cyber-jade']_&]:dark:border-emerald-400/20 bg-teal-50/70 dark:bg-amber-500/[0.06] [html[data-theme='cyber-jade']_&]:dark:bg-emerald-500/[0.06] flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
          <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
            <span className="font-semibold text-teal-700 dark:text-[#f0ca7d] [html[data-theme='cyber-jade']_&]:dark:text-emerald-300 uppercase tracking-wider">
              {todaySchedule.weekday} Focus
            </span>
            {todaySchedule.weekly_focus.project_focus && (
              <span className="text-slate-700 dark:text-zinc-200">
                <strong className="text-slate-500 dark:text-zinc-400 font-medium">Project:</strong>{' '}
                {todaySchedule.weekly_focus.project_focus}
              </span>
            )}
            {todaySchedule.weekly_focus.interview_prep_focus && (
              <span className="text-slate-700 dark:text-zinc-200">
                <strong className="text-slate-500 dark:text-zinc-400 font-medium">Interview Prep:</strong>{' '}
                {todaySchedule.weekly_focus.interview_prep_focus}
              </span>
            )}
          </div>
        </Card>
      )}

      {/* Live Stopwatch Priority Card */}
      <LiveStopwatchCard suggestedItem={nextAct} />

      {/* Selected Date Progress KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-4">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-zinc-400">Tasks ({activeDate})</div>
          <div className="font-display text-2xl font-bold text-slate-900 dark:text-white mt-1.5 tabular-nums">
            {progress?.completed_count ?? 0} / {progress?.total_scheduled ?? 0}
          </div>
          <div className="text-xs text-slate-500 dark:text-zinc-400 mt-1">
            Partial: {progress?.partially_completed_count ?? 0} • Missed: {progress?.missed_count ?? 0}
          </div>
        </Card>

        <Card className="p-4">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-zinc-400">Planned Hours</div>
          <div className="font-display text-2xl font-bold text-slate-900 dark:text-white mt-1.5 tabular-nums">
            {((progress?.total_planned_minutes ?? 0) / 60).toFixed(1)}h
          </div>
          <div className="text-xs text-slate-500 dark:text-zinc-400 mt-1">
            Effective (non-leave): {((progress?.effective_planned_minutes ?? 0) / 60).toFixed(1)}h
          </div>
        </Card>

        <Card className="p-4">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-zinc-400">Productive vs Break</div>
          <div className="font-display text-2xl font-bold text-teal-700 dark:text-[#f0ca7d] [html[data-theme='cyber-jade']_&]:dark:text-emerald-300 mt-1.5 tabular-nums">
            {formatSecondsHuman(progress?.productive_active_seconds ?? 0)}
          </div>
          <div className="text-xs text-slate-500 dark:text-zinc-400 mt-1">
            Break: {formatSecondsHuman(progress?.break_active_seconds ?? 0)} • Paused:{' '}
            {formatSecondsHuman(progress?.total_paused_seconds ?? 0)}
          </div>
        </Card>

        <Card className="p-4">
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-zinc-400">Daily Completion Rate</div>
          <div className="font-display text-2xl font-bold text-emerald-600 dark:text-emerald-400 mt-1.5 tabular-nums">
            {progress?.scheduled_completion_ratio ?? 0}%
          </div>
          <div className="w-full h-1.5 rounded-full bg-slate-200 dark:bg-white/[0.06] mt-2.5 overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-[#f0ca7d] to-emerald-400 [html[data-theme='cyber-jade']_&]:from-emerald-400 [html[data-theme='cyber-jade']_&]:to-cyan-400"
              style={{ width: `${Math.min(100, progress?.scheduled_completion_ratio ?? 0)}%` }}
            />
          </div>
        </Card>
      </div>

      {/* Next Scheduled Activity + Selected Date's Timetable */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <Card className="xl:col-span-1 flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-teal-600 dark:text-[#f0ca7d] [html[data-theme='cyber-jade']_&]:dark:text-emerald-300">
                Up Next ({activeDate})
              </span>
              {todaySchedule?.version && (
                <Badge className="bg-slate-100 dark:bg-white/[0.05] text-slate-700 dark:text-zinc-300 border-slate-200 dark:border-white/[0.08]">
                  v{todaySchedule.version.version_number}
                </Badge>
              )}
            </div>

            {nextAct ? (
              <>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white">{nextAct.activity.activity_name}</h3>
                <div className="flex flex-wrap gap-2">
                  <Badge
                    style={{
                      backgroundColor: `${nextAct.activity.category_color}22`,
                      borderColor: `${nextAct.activity.category_color}55`,
                    }}
                    className="text-slate-800 dark:text-slate-200"
                  >
                    {nextAct.activity.category_name_snapshot}
                  </Badge>
                  <Badge className="bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700">
                    {nextAct.activity.priority} Priority
                  </Badge>
                </div>
                <div className="text-sm text-slate-600 dark:text-slate-300 space-y-1 pt-1">
                  <div className="flex items-center gap-2">
                    <Clock className="h-4 w-4 text-slate-500" />
                    {nextAct.activity.start_time} – {nextAct.activity.end_time} (
                    {formatMinutesHuman(nextAct.activity.planned_duration_minutes)})
                  </div>
                  {nextAct.activity.description && (
                    <p className="text-xs text-slate-500 dark:text-slate-400">{nextAct.activity.description}</p>
                  )}
                  {nextAct.activity.expected_output && (
                    <p className="text-xs text-teal-700 dark:text-blue-300">Expected output: {nextAct.activity.expected_output}</p>
                  )}
                </div>
              </>
            ) : (
              <div className="py-6 text-center space-y-2">
                <CheckCircle2 className="h-8 w-8 text-emerald-600 dark:text-emerald-400 mx-auto" />
                <p className="text-sm font-medium text-slate-800 dark:text-slate-200">
                  {progress?.is_leave_day
                    ? 'Day marked as leave/holiday.'
                    : todaySchedule?.items.length
                      ? 'No upcoming scheduled tasks remaining for this date.'
                      : 'No activities scheduled for this date.'}
                </p>
              </div>
            )}
          </div>

          {nextAct && (
            <div className="flex gap-2 pt-4 mt-4 border-t border-slate-200 dark:border-slate-800">
              <Button
                className="flex-1"
                disabled={Boolean(activeSession)}
                onClick={() =>
                  startSession({
                    activity_id: nextAct.activity.id,
                    schedule_date: nextAct.schedule_date,
                  })
                }
              >
                <Play className="h-4 w-4 fill-current" />
                Start Now
              </Button>
              <Button
                variant="outline"
                onClick={() => skipActivity(nextAct.activity.id, nextAct.schedule_date)}
                title="Skip for this date"
              >
                <SkipForward className="h-4 w-4" />
              </Button>
            </div>
          )}
        </Card>

        <Card className="xl:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
                Schedule for {todaySchedule?.weekday || ''} ({activeDate})
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {todaySchedule?.version
                  ? `Master Excel: ${todaySchedule.version.source_filename} (v${todaySchedule.version.version_number})`
                  : 'Syncing master_timetable.xlsx...'}
              </p>
            </div>
            <Link to="/timetable" className="text-xs text-teal-600 dark:text-blue-400 hover:text-blue-300 inline-flex items-center gap-1">
              Full-Year Calendar <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {!todaySchedule?.items.length ? (
            <div className="rounded-xl border border-dashed border-slate-200 dark:border-slate-700 p-8 text-center space-y-2">
              <Calendar className="h-9 w-9 text-slate-500 mx-auto" />
              <div className="text-sm font-semibold text-slate-800 dark:text-slate-200">No activities scheduled</div>
              <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
                Your master Excel timetable (`backend/data/master_timetable.xlsx`) has no activities assigned to {activeDate}.
              </p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {todaySchedule.items.map((item) => {
                const isRunningThis =
                  activeSession?.activity_id === item.activity.id && activeSession.status !== 'completed'
                return (
                  <div
                    key={item.activity.id}
                    className={`rounded-xl border p-3.5 transition-all flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                      isRunningThis
                        ? 'bg-teal-50 dark:bg-indigo-500/[0.09] border-teal-300 dark:border-indigo-400/40 shadow-[inset_0_1px_0_rgba(255,255,255,0.06)]'
                        : item.status === 'missed'
                          ? 'bg-rose-50/80 dark:bg-rose-500/[0.05] border-rose-500/25'
                          : 'bg-slate-50/90 dark:bg-[#0c0e14]/90 border-slate-200 dark:border-white/[0.06] hover:border-slate-300 dark:hover:border-white/[0.14] hover:bg-white dark:hover:bg-[#11141d]'
                    }`}
                  >
                    <div className="space-y-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs font-semibold text-slate-600 dark:text-slate-300">
                          {item.activity.start_time}–{item.activity.end_time}
                        </span>
                        <span className="font-semibold text-sm text-slate-900 dark:text-white truncate">
                          {item.activity.activity_name}
                        </span>
                        <Badge
                          style={{
                            backgroundColor: `${item.activity.category_color}22`,
                            borderColor: `${item.activity.category_color}55`,
                          }}
                          className="text-slate-800 dark:text-slate-200"
                        >
                          {item.activity.category_name_snapshot}
                        </Badge>
                        <StatusBadge status={item.status} />
                      </div>
                      <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500 dark:text-slate-400">
                        <span>Planned: {formatMinutesHuman(item.activity.planned_duration_minutes)}</span>
                        <span>Actual: {formatHMS(item.tracked_seconds)}</span>
                        <span>{item.completion_percentage}%</span>
                        {item.status_reason && <span className="text-slate-600 dark:text-slate-300 italic">{item.status_reason}</span>}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                      {item.has_report && (
                        <Button size="sm" variant="outline" onClick={() => navigate('/history')}>
                          <FileText className="h-3.5 w-3.5" />
                          Report
                        </Button>
                      )}
                      {item.status !== 'completed' &&
                        item.status !== 'leave_exempt' &&
                        item.status !== 'rescheduled' &&
                        !isRunningThis && (
                          <Button
                            size="sm"
                            disabled={Boolean(activeSession)}
                            onClick={() =>
                              startSession({
                                activity_id: item.activity.id,
                                schedule_date: item.schedule_date,
                              })
                            }
                          >
                            <Play className="h-3.5 w-3.5 fill-current" />
                            Start
                          </Button>
                        )}
                      {isRunningThis && (
                        <Button size="sm" variant="secondary" onClick={() => navigate('/tracker')}>
                          Active
                        </Button>
                      )}
                      {item.status !== 'completed' && !isRunningThis && (
                        <>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => setRescheduleItem(item)}
                            title="Reschedule activity"
                          >
                            <Calendar className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => setStatusItem(item)}
                            title="Manually update status"
                          >
                            <Edit3 className="h-3.5 w-3.5" />
                          </Button>
                        </>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </Card>
      </div>

      <LeaveDayModal
        open={leaveOpen}
        onClose={() => setLeaveOpen(false)}
        dateIso={activeDate}
        existingType={progress?.leave_type}
        existingReason={progress?.leave_reason}
      />
      <RescheduleModal item={rescheduleItem} onClose={() => setRescheduleItem(null)} />
      <ManualStatusModal item={statusItem} onClose={() => setStatusItem(null)} />
    </div>
  )
}
