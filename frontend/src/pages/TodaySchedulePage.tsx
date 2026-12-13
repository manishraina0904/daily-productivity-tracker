import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Calendar, CalendarOff, Edit3, FileText, Play, SkipForward } from 'lucide-react'
import { LeaveDayModal, ManualStatusModal, RescheduleModal } from '@/components/timetable/TaskActionsModals'
import { Badge, Button, Card, Input, StatusBadge } from '@/components/ui/primitives'
import { apiRequest } from '@/lib/api'
import { formatHMS, formatMinutesHuman, todayISOInTimezone } from '@/lib/time'
import { useAuthStore } from '@/store/authStore'
import { useTimerStore } from '@/store/timerStore'
import type { DailyScheduleItem, DailyScheduleResponse } from '@/types'

export function TodaySchedulePage() {
  const navigate = useNavigate()
  const user = useAuthStore((s) => s.user)
  const { activeSession, startSession, skipActivity } = useTimerStore()
  const [selectedDate, setSelectedDate] = useState(() => todayISOInTimezone(user?.timezone))
  const [schedule, setSchedule] = useState<DailyScheduleResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [leaveOpen, setLeaveOpen] = useState(false)
  const [rescheduleItem, setRescheduleItem] = useState<DailyScheduleItem | null>(null)
  const [statusItem, setStatusItem] = useState<DailyScheduleItem | null>(null)

  const load = async (dt: string) => {
    setLoading(true)
    try {
      const res = await apiRequest<DailyScheduleResponse>(`/timetable/daily?target_date=${dt}`)
      setSchedule(res)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load(selectedDate)
  }, [selectedDate, activeSession?.id, activeSession?.status, leaveOpen, rescheduleItem, statusItem])

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Daily Schedule</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {schedule ? `${schedule.weekday}, ${schedule.schedule_date}` : 'Chronological schedule'}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Calendar className="h-4 w-4 text-slate-500 dark:text-slate-400" />
          <Input
            type="date"
            value={selectedDate}
            onChange={(e) => setSelectedDate(e.target.value)}
            className="w-auto"
          />
          <Button variant="outline" size="sm" onClick={() => setLeaveOpen(true)}>
            <CalendarOff className="h-4 w-4" />
            {schedule?.progress.is_leave_day ? 'Edit Leave' : 'Mark Leave'}
          </Button>
        </div>
      </div>

      {schedule?.progress.is_leave_day && (
        <Card className="border-indigo-500/40 bg-indigo-50/80 dark:bg-indigo-950/25 py-3 px-4 text-xs text-indigo-200">
          Marked as <strong>{schedule.progress.leave_type}</strong>
          {schedule.progress.leave_reason ? ` — ${schedule.progress.leave_reason}` : ''}. Activities on this day are leave-exempt.
        </Card>
      )}

      {loading ? (
        <Card>
          <div className="text-sm text-slate-500 dark:text-slate-400 py-8 text-center">Loading schedule...</div>
        </Card>
      ) : !schedule?.items.length ? (
        <Card className="text-center py-10 space-y-2">
          <div className="text-base font-semibold text-slate-900 dark:text-white">No activities scheduled</div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Your master Excel timetable has no activities assigned to {selectedDate}.
          </p>
        </Card>
      ) : (
        <div className="space-y-3">
          {schedule.items.map((item) => {
            const isRunningThis = activeSession?.activity_id === item.activity.id
            return (
              <Card key={item.activity.id} className="p-4">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-sm font-bold text-teal-700 dark:text-blue-300">
                        {item.activity.start_time} – {item.activity.end_time}
                      </span>
                      <h3 className="text-base font-semibold text-slate-900 dark:text-white">{item.activity.activity_name}</h3>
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
                    {item.activity.description && (
                      <p className="text-xs text-slate-500 dark:text-slate-400">{item.activity.description}</p>
                    )}
                    <div className="flex flex-wrap gap-4 text-xs text-slate-500 dark:text-slate-400">
                      <span>Planned: {formatMinutesHuman(item.activity.planned_duration_minutes)}</span>
                      <span>Tracked: {formatHMS(item.tracked_seconds)}</span>
                      <span>Priority: {item.activity.priority}</span>
                      {item.status_reason && <span className="text-slate-600 dark:text-slate-300 italic">{item.status_reason}</span>}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    {item.has_report && (
                      <Button size="sm" variant="outline" onClick={() => navigate('/history')}>
                        <FileText className="h-3.5 w-3.5" />
                        View Report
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
                    {item.status !== 'completed' && !isRunningThis && (
                      <>
                        <Button size="sm" variant="outline" onClick={() => setRescheduleItem(item)} title="Reschedule">
                          <Calendar className="h-3.5 w-3.5" />
                        </Button>
                        <Button size="sm" variant="outline" onClick={() => setStatusItem(item)} title="Update Status">
                          <Edit3 className="h-3.5 w-3.5" />
                        </Button>
                        {item.status !== 'skipped' && (
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={async () => {
                              await skipActivity(item.activity.id, item.schedule_date)
                              load(selectedDate)
                            }}
                          >
                            <SkipForward className="h-3.5 w-3.5" />
                            Skip
                          </Button>
                        )}
                      </>
                    )}
                  </div>
                </div>
              </Card>
            )
          })}
        </div>
      )}

      {schedule && schedule.unscheduled_sessions.length > 0 && (
        <Card>
          <h2 className="text-base font-semibold text-slate-900 dark:text-white mb-3">Unscheduled Sessions on {selectedDate}</h2>
          <div className="space-y-2">
            {schedule.unscheduled_sessions.map((s) => (
              <div key={s.id} className="flex items-center justify-between rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 px-3.5 py-2.5 text-sm">
                <div>
                  <span className="font-medium text-slate-900 dark:text-white">{s.activity_title}</span>
                  <span className="text-xs text-slate-500 dark:text-slate-400 ml-2">({s.category_name})</span>
                </div>
                <div className="font-mono text-xs text-teal-700 dark:text-blue-300">{formatHMS(s.current_elapsed_seconds)}</div>
              </div>
            ))}
          </div>
        </Card>
      )}

      <LeaveDayModal
        open={leaveOpen}
        onClose={() => setLeaveOpen(false)}
        dateIso={selectedDate}
        existingType={schedule?.progress.leave_type}
        existingReason={schedule?.progress.leave_reason}
      />
      <RescheduleModal item={rescheduleItem} onClose={() => setRescheduleItem(null)} />
      <ManualStatusModal item={statusItem} onClose={() => setStatusItem(null)} />
    </div>
  )
}
