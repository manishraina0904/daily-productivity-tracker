import { useNavigate } from 'react-router-dom'
import { ArrowRight, Calendar, CheckCircle2, Coffee, Play, SkipForward, Trophy } from 'lucide-react'
import { Badge, Button, Modal } from '@/components/ui/primitives'
import { formatMinutesHuman } from '@/lib/time'
import { useTimerStore } from '@/store/timerStore'

export function NextTaskModal() {
  const navigate = useNavigate()
  const {
    pendingNextTaskResult,
    clearPendingNextTask,
    startSession,
    skipActivity,
  } = useTimerStore()

  if (!pendingNextTaskResult) return null

  const { session, next_activity, all_tasks_finished_today } = pendingNextTaskResult

  return (
    <Modal
      open={true}
      onClose={clearPendingNextTask}
      title={all_tasks_finished_today ? 'All Scheduled Tasks Complete!' : 'Session Recorded'}
      maxWidth="max-w-lg"
    >
      <div className="space-y-5">
        <div className="flex items-start gap-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 p-4">
          <CheckCircle2 className="h-5 w-5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-emerald-200">
              Great! {session.activity_title} has been recorded.
            </div>
            <p className="text-xs text-emerald-300/80 mt-0.5">
              Completion report saved and session added to your productivity history.
            </p>
          </div>
        </div>

        {next_activity ? (
          <div className="rounded-xl bg-slate-50 dark:bg-slate-900/90 border border-slate-200 dark:border-slate-700/80 p-5 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-teal-600 dark:text-blue-400">
                {next_activity.activity.is_break ? 'Next Scheduled Break' : 'Next Scheduled Activity'}
              </span>
              <Badge
                style={{
                  backgroundColor: `${next_activity.activity.category_color}22`,
                  borderColor: `${next_activity.activity.category_color}55`,
                }}
                className="text-slate-800 dark:text-slate-200"
              >
                {next_activity.activity.category_name_snapshot}
              </Badge>
            </div>
            <h3 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
              {next_activity.activity.is_break && <Coffee className="h-5 w-5 text-lime-400" />}
              {next_activity.activity.activity_name}
            </h3>
            <div className="text-sm text-slate-600 dark:text-slate-300 space-y-1">
              <div>
                Scheduled: <span className="font-medium text-slate-900 dark:text-white">{next_activity.activity.start_time} – {next_activity.activity.end_time}</span>
              </div>
              <div>
                Expected duration:{' '}
                <span className="font-medium text-slate-900 dark:text-white">
                  {formatMinutesHuman(next_activity.activity.planned_duration_minutes)}
                </span>
              </div>
              {next_activity.activity.expected_output && (
                <div className="text-xs text-slate-500 dark:text-slate-400">Expected output: {next_activity.activity.expected_output}</div>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-2">
              <Button
                variant="primary"
                onClick={async () => {
                  clearPendingNextTask()
                  await startSession({
                    activity_id: next_activity.activity.id,
                    schedule_date: next_activity.schedule_date,
                  })
                }}
              >
                <Play className="h-4 w-4 fill-current" />
                START NEXT TASK
              </Button>
              <Button
                variant="secondary"
                onClick={async () => {
                  clearPendingNextTask()
                  await startSession({
                    activity_title: 'Short Break',
                    category_name: 'Breaks & Rest',
                    is_break: true,
                  })
                }}
              >
                <Coffee className="h-4 w-4" />
                TAKE A BREAK
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  clearPendingNextTask()
                  navigate('/schedule')
                }}
              >
                <Calendar className="h-4 w-4" />
                VIEW SCHEDULE
              </Button>
              <Button
                variant="ghost"
                onClick={async () => {
                  await skipActivity(next_activity.activity.id, next_activity.schedule_date, 'Skipped from next-task prompt')
                  clearPendingNextTask()
                }}
              >
                <SkipForward className="h-4 w-4" />
                SKIP THIS TASK
              </Button>
            </div>
          </div>
        ) : (
          <div className="rounded-xl bg-slate-50 dark:bg-slate-900/90 border border-slate-200 dark:border-slate-700/80 p-6 text-center space-y-3">
            <Trophy className="h-10 w-10 text-amber-600 dark:text-amber-400 mx-auto" />
            <h3 className="text-lg font-bold text-slate-900 dark:text-white">Daily Schedule Completed!</h3>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              No remaining scheduled activities for today. Review your achievements, lessons learned, and plan tomorrow.
            </p>
            <div className="flex justify-center gap-2 pt-2">
              <Button variant="outline" onClick={clearPendingNextTask}>
                Stay on Dashboard
              </Button>
              <Button
                onClick={() => {
                  clearPendingNextTask()
                  navigate('/reviews')
                }}
              >
                Open Daily Review
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}
      </div>
    </Modal>
  )
}
