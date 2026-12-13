import { useEffect, useState } from 'react'
import { Button, Input, Modal, Select, Textarea } from '@/components/ui/primitives'
import { todayISOInTimezone } from '@/lib/time'
import { useAuthStore } from '@/store/authStore'
import type { Category, ScheduledActivity } from '@/types'

const DAYS = ['Daily', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

export interface ActivityFormValues {
  schedule_date: string
  day_of_week: string
  activity_name: string
  category_id: number | null
  start_time: string
  end_time: string
  priority: 'High' | 'Medium' | 'Low'
  expected_output: string
  description: string
  recurrence_rule: 'Dated' | 'Daily' | 'Weekly' | 'Once'
  notes: string
  apply_from: string
}

export function ActivityEditorModal({
  open,
  onClose,
  categories,
  initial,
  onSave,
}: {
  open: boolean
  onClose: () => void
  categories: Category[]
  initial: ScheduledActivity | null
  onSave: (values: ActivityFormValues) => Promise<void>
}) {
  const userTz = useAuthStore((s) => s.user?.timezone)
  const today = todayISOInTimezone(userTz)

  const [form, setForm] = useState<ActivityFormValues>({
    schedule_date: '',
    day_of_week: 'Daily',
    activity_name: '',
    category_id: categories[0]?.id ?? null,
    start_time: '09:00',
    end_time: '10:00',
    priority: 'Medium',
    expected_output: '',
    description: '',
    recurrence_rule: 'Daily',
    notes: '',
    apply_from: today,
  })
  const [saving, setSaving] = useState(false)
  const [err, setErr] = useState('')

  useEffect(() => {
    if (initial) {
      setForm({
        schedule_date: initial.schedule_date || '',
        day_of_week: initial.day_of_week,
        activity_name: initial.activity_name,
        category_id: initial.category_id,
        start_time: initial.start_time,
        end_time: initial.end_time,
        priority: initial.priority,
        expected_output: initial.expected_output || '',
        description: initial.description || '',
        recurrence_rule: initial.recurrence_rule,
        notes: initial.notes || '',
        apply_from: today,
      })
    } else {
      setForm({
        schedule_date: '',
        day_of_week: 'Daily',
        activity_name: '',
        category_id: categories[0]?.id ?? null,
        start_time: '09:00',
        end_time: '10:00',
        priority: 'Medium',
        expected_output: '',
        description: '',
        recurrence_rule: 'Daily',
        notes: '',
        apply_from: today,
      })
    }
    setErr('')
  }, [initial, open, categories, today])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (form.end_time === form.start_time) {
      setErr('End time cannot equal start time.')
      return
    }
    setSaving(true)
    setErr('')
    try {
      await onSave(form)
      onClose()
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Failed to save activity')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={initial ? 'Edit Scheduled Activity' : 'Add Scheduled Activity'}
      subtitle="Historical tracking sessions are always preserved when updating the timetable."
    >
      <form onSubmit={submit} className="space-y-4">
        {err && <div className="rounded-xl bg-rose-500/15 border border-rose-500/40 px-3 py-2 text-xs text-rose-700 dark:text-rose-300">{err}</div>}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Activity Name *</label>
            <Input
              required
              value={form.activity_name}
              onChange={(e) => setForm({ ...form, activity_name: e.target.value })}
              placeholder="e.g., AI Project Development"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Category</label>
            <Select
              value={form.category_id ?? ''}
              onChange={(e) => setForm({ ...form, category_id: e.target.value ? Number(e.target.value) : null })}
            >
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Day</label>
            <Select value={form.day_of_week} onChange={(e) => setForm({ ...form, day_of_week: e.target.value })}>
              {DAYS.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Start Time</label>
            <Input
              type="time"
              required
              value={form.start_time}
              onChange={(e) => setForm({ ...form, start_time: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">End Time</label>
            <Input
              type="time"
              required
              value={form.end_time}
              onChange={(e) => setForm({ ...form, end_time: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Recurrence</label>
            <Select
              value={form.recurrence_rule}
              onChange={(e) => setForm({ ...form, recurrence_rule: e.target.value as ActivityFormValues['recurrence_rule'] })}
            >
              <option value="Dated">Specific Date</option>
              <option value="Daily">Daily</option>
              <option value="Weekly">Weekly</option>
              <option value="Once">Once</option>
            </Select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Specific Date (optional)</label>
            <Input
              type="date"
              value={form.schedule_date}
              onChange={(e) => setForm({ ...form, schedule_date: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Priority</label>
            <Select
              value={form.priority}
              onChange={(e) => setForm({ ...form, priority: e.target.value as ActivityFormValues['priority'] })}
            >
              <option value="High">High</option>
              <option value="Medium">Medium</option>
              <option value="Low">Low</option>
            </Select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Apply Changes From</label>
            <Input
              type="date"
              value={form.apply_from}
              onChange={(e) => setForm({ ...form, apply_from: e.target.value })}
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Expected Output</label>
          <Input
            value={form.expected_output}
            onChange={(e) => setForm({ ...form, expected_output: e.target.value })}
            placeholder="e.g., Working feature or 5 emails sent"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Description / Instructions</label>
          <Textarea
            rows={2}
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Notes</label>
          <Input value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={saving}>
            {saving ? 'Saving...' : initial ? 'Save Activity' : 'Create Activity'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
