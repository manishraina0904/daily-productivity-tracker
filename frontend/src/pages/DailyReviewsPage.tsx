import { useEffect, useState } from 'react'
import { BookOpen, CheckCircle2, Save } from 'lucide-react'
import { Button, Card, Input, Textarea } from '@/components/ui/primitives'
import { apiRequest } from '@/lib/api'
import { todayISOInTimezone } from '@/lib/time'
import { useAuthStore } from '@/store/authStore'
import { useUiStore } from '@/store/uiStore'
import type { DailyReview } from '@/types'

export function DailyReviewsPage() {
  const user = useAuthStore((s) => s.user)
  const pushToast = useUiStore((s) => s.pushToast)
  const [reviewDate, setReviewDate] = useState(() => todayISOInTimezone(user?.timezone))
  const [review, setReview] = useState<DailyReview | null>(null)
  const [achievements, setAchievements] = useState('')
  const [completedSummary, setCompletedSummary] = useState('')
  const [missedTasks, setMissedTasks] = useState('')
  const [lessons, setLessons] = useState('')
  const [builtSummary, setBuiltSummary] = useState('')
  const [jobApps, setJobApps] = useState(0)
  const [hrEmails, setHrEmails] = useState(0)
  const [blockers, setBlockers] = useState('')
  const [distractions, setDistractions] = useState('')
  const [tomorrowPriorities, setTomorrowPriorities] = useState('')
  const [saving, setSaving] = useState(false)

  const loadReview = async (dt: string) => {
    const res = await apiRequest<DailyReview>(`/reviews/${dt}`)
    setReview(res)
    setAchievements(res.achievements || '')
    setCompletedSummary(res.completed_activities_summary || '')
    setMissedTasks(res.missed_tasks || '')
    setLessons(res.lessons || '')
    setBuiltSummary(res.built_summary || '')
    setJobApps(res.job_applications_count || 0)
    setHrEmails(res.hr_emails_count || 0)
    setBlockers(res.blockers || '')
    setDistractions(res.distractions_summary || '')
    setTomorrowPriorities(res.tomorrow_priorities || '')
  }

  useEffect(() => {
    loadReview(reviewDate)
  }, [reviewDate])

  const saveReview = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      const saved = await apiRequest<DailyReview>('/reviews', {
        method: 'PUT',
        body: JSON.stringify({
          review_date: reviewDate,
          achievements,
          completed_activities_summary: completedSummary,
          missed_tasks: missedTasks,
          lessons,
          built_summary: builtSummary,
          job_applications_count: Number(jobApps),
          hr_emails_count: Number(hrEmails),
          blockers,
          distractions_summary: distractions,
          tomorrow_priorities: tomorrowPriorities,
        }),
      })
      setReview(saved)
      pushToast({ title: `Daily review saved for ${reviewDate}`, variant: 'success' })
    } finally {
      setSaving(false)
    }
  }

  const factual = review?.structured_summary

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Daily Review & Summary</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Factual summary generated strictly from your recorded sessions and completion reports.
          </p>
        </div>
        <Input type="date" value={reviewDate} onChange={(e) => setReviewDate(e.target.value)} className="w-44" />
      </div>

      {factual && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Card className="lg:col-span-1 space-y-4">
            <div className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-teal-600 dark:text-blue-400" />
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">Verified Day Facts</h2>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 p-3">
                <div className="text-slate-500 dark:text-slate-400">Tracked Active</div>
                <div className="text-lg font-bold text-teal-700 dark:text-blue-300">{factual.total_tracked_active_minutes}m</div>
              </div>
              <div className="rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 p-3">
                <div className="text-slate-500 dark:text-slate-400">Completed Tasks</div>
                <div className="text-lg font-bold text-emerald-700 dark:text-emerald-300">
                  {factual.completed_count} / {factual.total_scheduled}
                </div>
              </div>
            </div>

            <div className="space-y-2">
              <div className="text-xs font-semibold text-emerald-700 dark:text-emerald-300">Recorded Completed Work</div>
              {factual.completed_work.length === 0 ? (
                <div className="text-xs text-slate-500">No tracked completions recorded.</div>
              ) : (
                factual.completed_work.map((w, i) => (
                  <div key={i} className="text-xs text-slate-800 dark:text-slate-200 flex items-center justify-between bg-slate-50 dark:bg-slate-900/60 rounded-lg px-2.5 py-1.5">
                    <span className="inline-flex items-center gap-1.5">
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                      {w.activity}
                    </span>
                    <span className="font-mono text-slate-500 dark:text-slate-400">{w.tracked_minutes}m</span>
                  </div>
                ))
              )}
            </div>

            <div className="space-y-2">
              <div className="text-xs font-semibold text-amber-700 dark:text-amber-300">Incomplete / Missed Scheduled Tasks</div>
              {factual.incomplete_work.length === 0 ? (
                <div className="text-xs text-slate-500">None!</div>
              ) : (
                factual.incomplete_work.map((w, i) => (
                  <div key={i} className="text-xs text-slate-600 dark:text-slate-300 bg-slate-50 dark:bg-slate-900/60 rounded-lg px-2.5 py-1.5 flex justify-between">
                    <span>{w.activity}</span>
                    <span className="text-slate-500">{w.status}</span>
                  </div>
                ))
              )}
            </div>

            {factual.carry_forward_tasks.length > 0 && (
              <div className="space-y-1.5">
                <div className="text-xs font-semibold text-indigo-700 dark:text-violet-300">Carry-Forward Tasks</div>
                <ul className="text-xs text-slate-600 dark:text-slate-300 space-y-1 list-disc pl-4">
                  {factual.carry_forward_tasks.map((t, i) => (
                    <li key={i}>{t}</li>
                  ))}
                </ul>
              </div>
            )}
          </Card>

          <Card className="lg:col-span-2">
            <form onSubmit={saveReview} className="space-y-4">
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">End-of-Day Reflection</h2>
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  What were your biggest achievements today?
                </label>
                <Textarea rows={2} value={achievements} onChange={(e) => setAchievements(e.target.value)} />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                    Which planned activities were completed?
                  </label>
                  <Textarea rows={2} value={completedSummary} onChange={(e) => setCompletedSummary(e.target.value)} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                    Which activities were missed?
                  </label>
                  <Textarea rows={2} value={missedTasks} onChange={(e) => setMissedTasks(e.target.value)} />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">What did you learn?</label>
                  <Textarea rows={2} value={lessons} onChange={(e) => setLessons(e.target.value)} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">What did you build?</label>
                  <Textarea rows={2} value={builtSummary} onChange={(e) => setBuiltSummary(e.target.value)} />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">Job applications submitted</label>
                  <Input type="number" min={0} value={jobApps} onChange={(e) => setJobApps(Number(e.target.value))} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">HR emails sent</label>
                  <Input type="number" min={0} value={hrEmails} onChange={(e) => setHrEmails(Number(e.target.value))} />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">What problems prevented progress?</label>
                  <Textarea rows={2} value={blockers} onChange={(e) => setBlockers(e.target.value)} />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">What distracted you?</label>
                  <Textarea rows={2} value={distractions} onChange={(e) => setDistractions(e.target.value)} />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  What are your top priorities for tomorrow?
                </label>
                <Textarea rows={2} value={tomorrowPriorities} onChange={(e) => setTomorrowPriorities(e.target.value)} />
              </div>

              <div className="flex justify-end">
                <Button type="submit" disabled={saving}>
                  <Save className="h-4 w-4" />
                  {saving ? 'Saving...' : 'Save Daily Review'}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  )
}
