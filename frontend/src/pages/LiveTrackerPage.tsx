import { useState } from 'react'
import { Edit3, History } from 'lucide-react'
import { LiveStopwatchCard } from '@/components/stopwatch/LiveStopwatchCard'
import { Button, Card, Input, Modal } from '@/components/ui/primitives'
import { apiRequest } from '@/lib/api'
import { formatHMS, formatTimestampLocal } from '@/lib/time'
import { useAuthStore } from '@/store/authStore'
import { useTimerStore } from '@/store/timerStore'
import { useUiStore } from '@/store/uiStore'

export function LiveTrackerPage() {
  const user = useAuthStore((s) => s.user)
  const pushToast = useUiStore((s) => s.pushToast)
  const { activeSession, todaySchedule, refreshAll } = useTimerStore()

  const [adjustOpen, setAdjustOpen] = useState(false)
  const [minutesInput, setMinutesInput] = useState('')
  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)

  const openAdjust = () => {
    if (!activeSession) return
    setMinutesInput(String(Math.round(activeSession.accumulated_active_seconds / 60)))
    setReason('')
    setAdjustOpen(true)
  }

  const handleAdjust = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!activeSession) return
    setSaving(true)
    try {
      await apiRequest(`/sessions/${activeSession.id}/adjust`, {
        method: 'POST',
        body: JSON.stringify({
          adjusted_active_seconds: Math.max(0, Math.round(Number(minutesInput) * 60)),
          reason,
        }),
      })
      pushToast({
        title: 'Time adjusted with audit log',
        description: `Updated active duration to ${minutesInput} minutes.`,
        variant: 'success',
      })
      setAdjustOpen(false)
      await refreshAll(activeSession.schedule_date)
    } catch (err) {
      pushToast({
        title: 'Adjustment failed',
        description: err instanceof Error ? err.message : 'Pause the session before adjusting time.',
        variant: 'error',
      })
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Live Stopwatch & Session Tracker</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Timestamp-backed timing persists across browser refreshes, background suspension, and devices.
        </p>
      </div>

      <LiveStopwatchCard suggestedItem={todaySchedule?.next_activity} />

      {activeSession && (
        <Card>
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <History className="h-4 w-4 text-teal-600 dark:text-blue-400" />
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">Session Event Log</h2>
            </div>
            {activeSession.status !== 'running' && (
              <Button size="sm" variant="outline" onClick={openAdjust}>
                <Edit3 className="h-3.5 w-3.5" />
                Manual Time Correction
              </Button>
            )}
          </div>
          <div className="space-y-2">
            {activeSession.events.map((ev) => (
              <div
                key={ev.id}
                className="flex items-center justify-between rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 px-3.5 py-2 text-xs"
              >
                <div>
                  <span className="font-semibold uppercase text-teal-700 dark:text-blue-300 mr-2">{ev.event_type}</span>
                  <span className="text-slate-600 dark:text-slate-300">{ev.notes || ''}</span>
                </div>
                <span className="font-mono text-slate-500 dark:text-slate-400">
                  {formatTimestampLocal(ev.event_timestamp, user?.timezone)}
                </span>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Modal
        open={adjustOpen}
        onClose={() => setAdjustOpen(false)}
        title="Manual Time Correction"
        subtitle="All manual adjustments are recorded in the permanent audit trail."
        maxWidth="max-w-md"
      >
        <form onSubmit={handleAdjust} className="space-y-4">
          <div className="text-xs text-slate-500 dark:text-slate-400">
            Current active time: <span className="font-mono text-slate-900 dark:text-white">{formatHMS(activeSession?.accumulated_active_seconds || 0)}</span>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Corrected Active Minutes *</label>
            <Input
              type="number"
              min="0"
              step="1"
              required
              value={minutesInput}
              onChange={(e) => setMinutesInput(e.target.value)}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Reason for Audit Log *</label>
            <Input
              required
              minLength={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="e.g., Forgot to resume after phone call"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setAdjustOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? 'Applying...' : 'Apply Correction'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
