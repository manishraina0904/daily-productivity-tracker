import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Coffee,
  Pause,
  Play,
  Plus,
  Square,
  Trash2,
  Clock,
  CheckCircle2,
} from 'lucide-react'
import { Badge, Button, Card, Input, Modal, Select } from '@/components/ui/primitives'
import { computeLiveElapsedSeconds, formatHMS, formatMinutesHuman, formatTimestampLocal } from '@/lib/time'
import { useAuthStore } from '@/store/authStore'
import { useTimerStore } from '@/store/timerStore'
import type { DailyScheduleItem } from '@/types'

export function LiveStopwatchCard({ suggestedItem }: { suggestedItem?: DailyScheduleItem | null }) {
  const user = useAuthStore((s) => s.user)
  const {
    activeSession,
    categories,
    startSession,
    pauseActive,
    resumeActive,
    stopActive,
    discardActive,
    setCompletionModalOpen,
  } = useTimerStore()

  const [nowMs, setNowMs] = useState(Date.now())
  const [confirmDiscard, setConfirmDiscard] = useState(false)
  const [unscheduledOpen, setUnscheduledOpen] = useState(false)
  const [customTitle, setCustomTitle] = useState('')
  const [customCategoryId, setCustomCategoryId] = useState<string>('')
  const [customIsBreak, setCustomIsBreak] = useState(false)

  useEffect(() => {
    const tick = () => setNowMs(Date.now())
    const interval = setInterval(tick, 250)
    const onVis = () => {
      if (document.visibilityState === 'visible') tick()
    }
    window.addEventListener('visibilitychange', onVis)
    window.addEventListener('focus', tick)
    return () => {
      clearInterval(interval)
      window.removeEventListener('visibilitychange', onVis)
      window.removeEventListener('focus', tick)
    }
  }, [])

  const elapsedSeconds = computeLiveElapsedSeconds(activeSession, nowMs)
  const plannedSeconds = activeSession?.planned_duration_minutes
    ? activeSession.planned_duration_minutes * 60
    : suggestedItem?.activity.planned_duration_minutes
      ? suggestedItem.activity.planned_duration_minutes * 60
      : 0

  const remainingSeconds = plannedSeconds > 0 ? plannedSeconds - elapsedSeconds : null
  const isOvertime = remainingSeconds !== null && remainingSeconds < 0
  const progressPct = plannedSeconds > 0 ? Math.min(100, Math.round((elapsedSeconds / plannedSeconds) * 100)) : 0

  const handleStartCustom = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!customTitle.trim()) return
    await startSession({
      activity_title: customTitle.trim(),
      category_id: customCategoryId ? Number(customCategoryId) : null,
      is_break: customIsBreak,
    })
    setCustomTitle('')
    setUnscheduledOpen(false)
  }

  return (
    <>
      <Card className="studio-hero relative overflow-hidden">
        <div className="absolute inset-x-0 top-0 h-[3px] bg-white/[0.06]">
          <div
            className={`h-full transition-all duration-300 ${
              isOvertime
                ? 'bg-rose-500'
                : 'bg-gradient-to-r from-[#f0ca7d] via-amber-400 to-emerald-400 [html[data-theme="cyber-jade"]_&]:from-emerald-400 [html[data-theme="cyber-jade"]_&]:to-cyan-400'
            }`}
            style={{ width: `${activeSession ? progressPct : 0}%` }}
          />
        </div>

        {activeSession ? (
          <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6 pt-1">
            <div className="space-y-2 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <Badge
                  className={
                    activeSession.status === 'running'
                      ? 'bg-blue-500/20 text-teal-700 dark:text-blue-300 border-blue-500/40'
                      : activeSession.status === 'paused'
                        ? 'bg-amber-500/20 text-amber-700 dark:text-amber-300 border-amber-500/40'
                        : 'bg-violet-500/20 text-indigo-700 dark:text-violet-300 border-violet-500/40'
                  }
                >
                  <span
                    className={`h-2 w-2 rounded-full ${
                      activeSession.status === 'running'
                        ? 'bg-blue-400 animate-pulse'
                        : activeSession.status === 'paused'
                          ? 'bg-amber-400'
                          : 'bg-violet-400'
                    }`}
                  />
                  {activeSession.status === 'running'
                    ? 'LIVE TRACKING'
                    : activeSession.status === 'paused'
                      ? 'PAUSED'
                      : 'AWAITING COMPLETION REPORT'}
                </Badge>
                <Badge
                  className="border-slate-200 dark:border-slate-700 text-slate-800 dark:text-slate-200"
                  style={{ backgroundColor: `${activeSession.category_color}22`, borderColor: `${activeSession.category_color}55` }}
                >
                  {activeSession.category_name}
                </Badge>
                {activeSession.is_unscheduled && (
                  <Badge className="bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700">Unscheduled</Badge>
                )}
              </div>

              <h2 className="text-xl sm:text-2xl font-bold text-slate-900 dark:text-white">{activeSession.activity_title}</h2>

              <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-500 dark:text-slate-400">
                {activeSession.planned_start_time && activeSession.planned_end_time && (
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5 text-slate-500" />
                    Planned: {activeSession.planned_start_time} – {activeSession.planned_end_time} (
                    {formatMinutesHuman(activeSession.planned_duration_minutes || 0)})
                  </span>
                )}
                <span>Started: {formatTimestampLocal(activeSession.started_at, user?.timezone)}</span>
                <span>Pauses: {activeSession.pause_count}</span>
                {activeSession.total_paused_seconds > 0 && (
                  <span>Paused time: {formatHMS(activeSession.total_paused_seconds)}</span>
                )}
              </div>
            </div>

            <div className="flex flex-col sm:flex-row lg:flex-col xl:flex-row items-start sm:items-center gap-5">
              <div className="text-left sm:text-right">
                <div className="font-mono text-4xl sm:text-5xl font-bold tracking-tight text-slate-900 dark:text-white tabular-nums">
                  {formatHMS(elapsedSeconds)}
                </div>
                {remainingSeconds !== null && (
                  <div className={`text-xs mt-1 font-medium ${isOvertime ? 'text-amber-600 dark:text-amber-400' : 'text-slate-500 dark:text-slate-400'}`}>
                    {isOvertime ? (
                      <span className="inline-flex items-center gap-1">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        Over planned by {formatHMS(Math.abs(remainingSeconds))}
                      </span>
                    ) : (
                      <span>Remaining planned: {formatHMS(remainingSeconds)}</span>
                    )}
                  </div>
                )}
              </div>

              <div className="flex flex-wrap gap-2">
                {activeSession.status === 'running' && (
                  <Button variant="secondary" onClick={pauseActive}>
                    <Pause className="h-4 w-4" />
                    PAUSE
                  </Button>
                )}
                {activeSession.status === 'paused' && (
                  <Button variant="success" onClick={resumeActive}>
                    <Play className="h-4 w-4" />
                    RESUME
                  </Button>
                )}
                {activeSession.status === 'awaiting_report' ? (
                  <Button variant="primary" onClick={() => setCompletionModalOpen(true)}>
                    <CheckCircle2 className="h-4 w-4" />
                    COMPLETE REPORT
                  </Button>
                ) : (
                  <Button variant="danger" onClick={stopActive}>
                    <Square className="h-4 w-4" />
                    STOP
                  </Button>
                )}
                <Button variant="ghost" size="sm" onClick={() => setConfirmDiscard(true)} title="Discard session">
                  <Trash2 className="h-4 w-4 text-slate-500 dark:text-slate-400 hover:text-rose-400" />
                </Button>
              </div>
            </div>
          </div>
        ) : (
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-5 pt-1">
            <div className="space-y-1.5">
              <div className="text-xs font-semibold uppercase tracking-wider text-teal-600 dark:text-blue-400">
                {suggestedItem ? 'Ready to Start Scheduled Activity' : 'No Active Stopwatch'}
              </div>
              {suggestedItem ? (
                <>
                  <h2 className="text-xl sm:text-2xl font-bold text-slate-900 dark:text-white">{suggestedItem.activity.activity_name}</h2>
                  <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500 dark:text-slate-400">
                    <Badge
                      style={{
                        backgroundColor: `${suggestedItem.activity.category_color}22`,
                        borderColor: `${suggestedItem.activity.category_color}55`,
                      }}
                      className="text-slate-800 dark:text-slate-200"
                    >
                      {suggestedItem.activity.category_name_snapshot}
                    </Badge>
                    <span>
                      {suggestedItem.activity.start_time} – {suggestedItem.activity.end_time} (
                      {formatMinutesHuman(suggestedItem.activity.planned_duration_minutes)})
                    </span>
                    {suggestedItem.activity.expected_output && (
                      <span className="text-slate-600 dark:text-slate-300">Goal: {suggestedItem.activity.expected_output}</span>
                    )}
                  </div>
                </>
              ) : (
                <>
                  <h2 className="text-xl font-semibold text-slate-900 dark:text-white">No pending scheduled task right now</h2>
                  <p className="text-sm text-slate-500 dark:text-slate-400">
                    Import an Excel timetable or start an unscheduled focus session or break.
                  </p>
                </>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div className="font-mono text-3xl font-semibold text-slate-500 tabular-nums mr-2">00:00:00</div>
              {suggestedItem && (
                <Button
                  size="lg"
                  onClick={() =>
                    startSession({
                      activity_id: suggestedItem.activity.id,
                      schedule_date: suggestedItem.schedule_date,
                    })
                  }
                >
                  <Play className="h-4 w-4 fill-current" />
                  START
                </Button>
              )}
              <Button variant="outline" onClick={() => setUnscheduledOpen(true)}>
                <Plus className="h-4 w-4" />
                Unscheduled Task
              </Button>
              <Button
                variant="secondary"
                onClick={() =>
                  startSession({
                    activity_title: 'Quick Break',
                    category_name: 'Breaks & Rest',
                    is_break: true,
                  })
                }
              >
                <Coffee className="h-4 w-4" />
                Track Break
              </Button>
            </div>
          </div>
        )}
      </Card>

      {/* Confirm Discard Dialog */}
      <Modal
        open={confirmDiscard}
        onClose={() => setConfirmDiscard(false)}
        title="Discard active session?"
        subtitle="This will cancel the running timer without saving a completion report."
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Are you sure you want to discard{' '}
            <span className="font-semibold text-slate-900 dark:text-white">{activeSession?.activity_title}</span>? An audit record will be
            kept, and the activity will return to pending.
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setConfirmDiscard(false)}>
              Keep Session
            </Button>
            <Button
              variant="danger"
              onClick={async () => {
                await discardActive('Discarded by user')
                setConfirmDiscard(false)
              }}
            >
              Confirm Discard
            </Button>
          </div>
        </div>
      </Modal>

      {/* Start Unscheduled Task Modal */}
      <Modal
        open={unscheduledOpen}
        onClose={() => setUnscheduledOpen(false)}
        title="Start Unscheduled Activity"
        subtitle="Track ad-hoc work outside your imported Excel timetable."
        maxWidth="max-w-md"
      >
        <form onSubmit={handleStartCustom} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">Activity Name *</label>
            <Input
              required
              value={customTitle}
              onChange={(e) => setCustomTitle(e.target.value)}
              placeholder="e.g., Urgent production bugfix"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">Category</label>
            <Select value={customCategoryId} onChange={(e) => setCustomCategoryId(e.target.value)}>
              <option value="">General</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={customIsBreak}
              onChange={(e) => setCustomIsBreak(e.target.checked)}
              className="rounded border-slate-600 bg-slate-100 dark:bg-slate-800"
            />
            Mark this as a break / rest session
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setUnscheduledOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">
              <Play className="h-4 w-4" />
              Start Stopwatch
            </Button>
          </div>
        </form>
      </Modal>
    </>
  )
}
