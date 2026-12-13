import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CheckCircle2, RotateCcw, Save, Star } from 'lucide-react'
import { Button, Input, Modal, Select, Textarea } from '@/components/ui/primitives'
import { clearReportDraft, loadReportDraft, saveReportDraft } from '@/lib/offlineQueue'
import { formatHMS, formatMinutesHuman, formatTimestampLocal } from '@/lib/time'
import { useAuthStore } from '@/store/authStore'
import { useTimerStore } from '@/store/timerStore'
import { useUiStore } from '@/store/uiStore'
import type { CompletionReport } from '@/types'

export function CompletionReportModal() {
  const navigate = useNavigate()
  const user = useAuthStore((s) => s.user)
  const pushToast = useUiStore((s) => s.pushToast)
  const {
    activeSession,
    isCompletionModalOpen,
    submitCompletionReport,
    cancelStopActive,
    startSession,
    clearPendingNextTask,
  } = useTimerStore()

  const [accomplished, setAccomplished] = useState('')
  const [specificWork, setSpecificWork] = useState('')
  const [deliverables, setDeliverables] = useState('')
  const [problems, setProblems] = useState('')
  const [completionStatus, setCompletionStatus] = useState<CompletionReport['completion_status']>('Fully completed')
  const [remainingWork, setRemainingWork] = useState('')
  const [nextSessionPlan, setNextSessionPlan] = useState('')
  const [rating, setRating] = useState(4)
  const [distractions, setDistractions] = useState<CompletionReport['distractions']>('No distractions')
  const [additionalNotes, setAdditionalNotes] = useState('')
  const [submitting, setSubmitting] = useState(false)

  // Restore saved draft for this session when modal opens
  useEffect(() => {
    if (!activeSession || activeSession.status !== 'awaiting_report') return
    const draft = loadReportDraft(activeSession.id)
    if (draft) {
      setAccomplished(String(draft.accomplished || ''))
      setSpecificWork(String(draft.specificWork || ''))
      setDeliverables(String(draft.deliverables || ''))
      setProblems(String(draft.problems || ''))
      setCompletionStatus((draft.completionStatus as CompletionReport['completion_status']) || 'Fully completed')
      setRemainingWork(String(draft.remainingWork || ''))
      setNextSessionPlan(String(draft.nextSessionPlan || ''))
      setRating(Number(draft.rating || 4))
      setDistractions((draft.distractions as CompletionReport['distractions']) || 'No distractions')
      setAdditionalNotes(String(draft.additionalNotes || ''))
    } else {
      setAccomplished('')
      setSpecificWork('')
      setDeliverables('')
      setProblems('')
      setCompletionStatus('Fully completed')
      setRemainingWork('')
      setNextSessionPlan('')
      setRating(4)
      setDistractions('No distractions')
      setAdditionalNotes('')
    }
  }, [activeSession?.id, activeSession?.status])

  // Auto-save draft continuously
  useEffect(() => {
    if (!activeSession || activeSession.status !== 'awaiting_report') return
    saveReportDraft(activeSession.id, {
      accomplished,
      specificWork,
      deliverables,
      problems,
      completionStatus,
      remainingWork,
      nextSessionPlan,
      rating,
      distractions,
      additionalNotes,
    })
  }, [
    activeSession,
    accomplished,
    specificWork,
    deliverables,
    problems,
    completionStatus,
    remainingWork,
    nextSessionPlan,
    rating,
    distractions,
    additionalNotes,
  ])

  if (!activeSession || activeSession.status !== 'awaiting_report' || !isCompletionModalOpen) {
    return null
  }

  const handleSubmit = async (mode: 'save' | 'start_next' | 'finish_day') => {
    if (!accomplished.trim()) {
      pushToast({
        title: 'Accomplishments required',
        description: 'Please answer Question 1 before saving your report.',
        variant: 'warning',
      })
      return
    }
    setSubmitting(true)
    try {
      const result = await submitCompletionReport(activeSession.id, {
        accomplished: accomplished.trim(),
        specific_work: specificWork.trim() || null,
        deliverables: deliverables.trim() || null,
        problems: problems.trim() || null,
        completion_status: completionStatus,
        remaining_work: remainingWork.trim() || null,
        next_session_plan: nextSessionPlan.trim() || null,
        productivity_rating: rating,
        distractions,
        additional_notes: additionalNotes.trim() || null,
      })
      clearReportDraft(activeSession.id)

      if (mode === 'start_next' && result.next_activity) {
        clearPendingNextTask()
        await startSession({
          activity_id: result.next_activity.activity.id,
          schedule_date: result.next_activity.schedule_date,
        })
      } else if (mode === 'finish_day') {
        clearPendingNextTask()
        navigate('/reviews')
      }
    } catch (err) {
      pushToast({
        title: 'Could not save report',
        description: err instanceof Error ? err.message : 'Unexpected error',
        variant: 'error',
      })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      open={true}
      title="Session Completion Report"
      subtitle="Draft auto-saved locally. Record your actual work before moving on."
      maxWidth="max-w-3xl"
    >
      <div className="space-y-5">
        {/* Basic Info Summary */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 rounded-xl bg-slate-50 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 p-4 text-xs">
          <div>
            <div className="text-slate-500 dark:text-slate-400">Activity</div>
            <div className="font-semibold text-slate-900 dark:text-white mt-0.5">{activeSession.activity_title}</div>
          </div>
          <div>
            <div className="text-slate-500 dark:text-slate-400">Scheduled Window</div>
            <div className="font-medium text-slate-800 dark:text-slate-200 mt-0.5">
              {activeSession.planned_start_time && activeSession.planned_end_time
                ? `${activeSession.planned_start_time} – ${activeSession.planned_end_time}`
                : 'Unscheduled'}
            </div>
          </div>
          <div>
            <div className="text-slate-500 dark:text-slate-400">Actual Window</div>
            <div className="font-medium text-slate-800 dark:text-slate-200 mt-0.5">
              {formatTimestampLocal(activeSession.started_at, user?.timezone)} –{' '}
              {formatTimestampLocal(activeSession.ended_at, user?.timezone)}
            </div>
          </div>
          <div>
            <div className="text-slate-500 dark:text-slate-400">Active / Planned / Pauses</div>
            <div className="font-mono font-semibold text-teal-700 dark:text-blue-300 mt-0.5">
              {formatHMS(activeSession.accumulated_active_seconds)}
              {activeSession.planned_duration_minutes
                ? ` / ${formatMinutesHuman(activeSession.planned_duration_minutes)}`
                : ''}{' '}
              ({activeSession.pause_count} pauses)
            </div>
          </div>
        </div>

        {/* Questions 1 - 10 */}
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-800 dark:text-slate-200 mb-1.5">
              1. What did you accomplish during this session? *
            </label>
            <Textarea
              rows={3}
              required
              value={accomplished}
              onChange={(e) => setAccomplished(e.target.value)}
              placeholder="Summarize your concrete progress, outcomes, or lessons completed..."
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">
                2. What specific work did you complete?
              </label>
              <Input
                value={specificWork}
                onChange={(e) => setSpecificWork(e.target.value)}
                placeholder="e.g., Built API router & 3 unit tests"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">
                3. Files, documents, code or deliverables created
              </label>
              <Input
                value={deliverables}
                onChange={(e) => setDeliverables(e.target.value)}
                placeholder="e.g., session_service.py, PR #12"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">
                4. What problems did you encounter?
              </label>
              <Textarea
                rows={2}
                value={problems}
                onChange={(e) => setProblems(e.target.value)}
                placeholder="Blockers, bugs, unclear specs, or 'None'"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">
                5. Were you able to achieve the expected outcome?
              </label>
              <Select
                value={completionStatus}
                onChange={(e) => setCompletionStatus(e.target.value as CompletionReport['completion_status'])}
              >
                <option value="Fully completed">Fully completed</option>
                <option value="Partially completed">Partially completed</option>
                <option value="Not completed">Not completed</option>
                <option value="Blocked">Blocked</option>
              </Select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">
                6. What remains to be completed?
              </label>
              <Textarea
                rows={2}
                value={remainingWork}
                onChange={(e) => setRemainingWork(e.target.value)}
                placeholder="Unfinished subtasks or follow-ups..."
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">
                7. What should be done in the next session?
              </label>
              <Textarea
                rows={2}
                value={nextSessionPlan}
                onChange={(e) => setNextSessionPlan(e.target.value)}
                placeholder="Clear starting point for next time..."
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-2">
                8. How productive was this session? ({rating}/5)
              </label>
              <div className="flex items-center gap-2">
                {[1, 2, 3, 4, 5].map((val) => (
                  <button
                    key={val}
                    type="button"
                    onClick={() => setRating(val)}
                    className={`flex items-center gap-1 px-3 py-2 rounded-xl border text-sm font-medium transition ${
                      rating === val
                        ? 'bg-blue-600/25 border-blue-500 text-blue-200'
                        : 'bg-slate-100 dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-500 dark:text-slate-400 hover:text-white'
                    }`}
                  >
                    <Star className={`h-4 w-4 ${val <= rating ? 'fill-amber-400 text-amber-600 dark:text-amber-400' : ''}`} />
                    {val}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">
                9. Were there any distractions?
              </label>
              <Select
                value={distractions}
                onChange={(e) => setDistractions(e.target.value as CompletionReport['distractions'])}
              >
                <option value="No distractions">No distractions</option>
                <option value="Phone usage">Phone usage</option>
                <option value="Social media">Social media</option>
                <option value="Unplanned interruptions">Unplanned interruptions</option>
                <option value="Other">Other</option>
              </Select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1.5">10. Additional notes</label>
            <Textarea
              rows={2}
              value={additionalNotes}
              onChange={(e) => setAdditionalNotes(e.target.value)}
              placeholder="Reflections, links, or reminders..."
            />
          </div>
        </div>

        {/* Form Actions */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-slate-200 dark:border-slate-800">
          <Button type="button" variant="ghost" disabled={submitting} onClick={cancelStopActive}>
            <RotateCcw className="h-4 w-4" />
            Cancel and Return to Session
          </Button>
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="secondary" disabled={submitting} onClick={() => handleSubmit('finish_day')}>
              Save and Finish Day
            </Button>
            <Button type="button" variant="outline" disabled={submitting} onClick={() => handleSubmit('save')}>
              <Save className="h-4 w-4" />
              Save Report
            </Button>
            <Button type="button" variant="primary" disabled={submitting} onClick={() => handleSubmit('start_next')}>
              <CheckCircle2 className="h-4 w-4" />
              Save and Start Next Task
            </Button>
          </div>
        </div>
      </div>
    </Modal>
  )
}
