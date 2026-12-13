import { useEffect, useState } from 'react'
import { Button, Input, Modal, Select } from '@/components/ui/primitives'
import { useTimerStore } from '@/store/timerStore'
import type { DailyScheduleItem } from '@/types'

export function LeaveDayModal({
  open,
  onClose,
  dateIso,
  existingType,
  existingReason,
}: {
  open: boolean
  onClose: () => void
  dateIso: string
  existingType?: string | null
  existingReason?: string | null
}) {
  const { setLeaveDay, removeLeaveDay } = useTimerStore()
  const [leaveType, setLeaveType] = useState<'leave' | 'holiday'>('leave')
  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (open) {
      setLeaveType(existingType === 'holiday' ? 'holiday' : 'leave')
      setReason(existingReason || '')
    }
  }, [open, existingType, existingReason])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      await setLeaveDay(dateIso, leaveType, reason.trim() || undefined)
      onClose()
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Mark ${dateIso} as Leave / Holiday`}
      subtitle="Original scheduled activities remain preserved as leave-exempt and excluded from productive totals."
      maxWidth="max-w-md"
    >
      <form onSubmit={submit} className="space-y-4">
        <div>
          <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Type</label>
          <Select value={leaveType} onChange={(e) => setLeaveType(e.target.value as 'leave' | 'holiday')}>
            <option value="leave">Personal Leave</option>
            <option value="holiday">Public / Planned Holiday</option>
          </Select>
        </div>
        <div>
          <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Reason / Notes</label>
          <Input
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="e.g., Sick leave, family event, national holiday"
          />
        </div>
        <div className="flex items-center justify-between gap-2 pt-2">
          {existingType ? (
            <Button
              type="button"
              variant="danger"
              size="sm"
              disabled={saving}
              onClick={async () => {
                setSaving(true)
                try {
                  await removeLeaveDay(dateIso)
                  onClose()
                } finally {
                  setSaving(false)
                }
              }}
            >
              Remove Leave
            </Button>
          ) : (
            <div />
          )}
          <div className="flex gap-2">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving}>
              {saving ? 'Saving...' : 'Save Leave / Holiday'}
            </Button>
          </div>
        </div>
      </form>
    </Modal>
  )
}

export function RescheduleModal({
  item,
  onClose,
}: {
  item: DailyScheduleItem | null
  onClose: () => void
}) {
  const { rescheduleActivity } = useTimerStore()
  const [toDate, setToDate] = useState('')
  const [startTime, setStartTime] = useState('')
  const [endTime, setEndTime] = useState('')
  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (item) {
      const d = new Date(`${item.schedule_date}T00:00:00`)
      d.setDate(d.getDate() + 1)
      setToDate(d.toISOString().slice(0, 10))
      setStartTime(item.activity.start_time)
      setEndTime(item.activity.end_time)
      setReason('')
    }
  }, [item])

  if (!item) return null

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      await rescheduleActivity({
        activityId: item.activity.id,
        fromDate: item.schedule_date,
        toDate,
        newStartTime: startTime,
        newEndTime: endTime,
        reason: reason.trim() || undefined,
      })
      onClose()
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={true}
      onClose={onClose}
      title={`Reschedule: ${item.activity.activity_name}`}
      subtitle={`Moving from ${item.schedule_date} (${item.activity.start_time}–${item.activity.end_time})`}
      maxWidth="max-w-md"
    >
      <form onSubmit={submit} className="space-y-4">
        <div>
          <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">New Date *</label>
          <Input type="date" required value={toDate} onChange={(e) => setToDate(e.target.value)} />
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Start Time</label>
            <Input type="time" required value={startTime} onChange={(e) => setStartTime(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">End Time</label>
            <Input type="time" required value={endTime} onChange={(e) => setEndTime(e.target.value)} />
          </div>
        </div>
        <div>
          <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Reason</label>
          <Input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Optional reschedule note" />
        </div>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={saving}>
            {saving ? 'Rescheduling...' : 'Reschedule'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export function ManualStatusModal({
  item,
  onClose,
}: {
  item: DailyScheduleItem | null
  onClose: () => void
}) {
  const { setManualActivityStatus } = useTimerStore()
  const [status, setStatus] = useState<'completed' | 'partially_completed' | 'missed' | 'skipped' | 'leave_exempt'>('partially_completed')
  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (item) {
      setStatus(item.status === 'missed' ? 'partially_completed' : 'completed')
      setReason('')
    }
  }, [item])

  if (!item) return null

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      await setManualActivityStatus({
        activityId: item.activity.id,
        scheduleDate: item.schedule_date,
        status,
        reason: reason.trim() || undefined,
      })
      onClose()
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={true}
      onClose={onClose}
      title={`Update Status: ${item.activity.activity_name}`}
      subtitle="Manual corrections are recorded in the permanent audit trail."
      maxWidth="max-w-md"
    >
      <form onSubmit={submit} className="space-y-4">
        <div>
          <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Status for {item.schedule_date}</label>
          <Select value={status} onChange={(e) => setStatus(e.target.value as typeof status)}>
            <option value="completed">Completed</option>
            <option value="partially_completed">Partially Completed</option>
            <option value="missed">Missed</option>
            <option value="skipped">Skipped</option>
            <option value="leave_exempt">Leave Exempt</option>
          </Select>
        </div>
        <div>
          <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Reason *</label>
          <Input
            required
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="e.g., Completed offline without starting timer"
          />
        </div>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={saving}>
            {saving ? 'Updating...' : 'Save Status'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
