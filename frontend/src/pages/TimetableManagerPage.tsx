import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Calendar,
  ChevronLeft,
  ChevronRight,
  Copy,
  Download,
  Edit2,
  Layers,
  Plus,
  RefreshCw,
  RotateCcw,
  Trash2,
} from 'lucide-react'
import { ActivityEditorModal, type ActivityFormValues } from '@/components/timetable/ActivityEditorModal'
import { Badge, Button, Card, Input, Modal } from '@/components/ui/primitives'
import { apiRequest, downloadFileFromApi } from '@/lib/api'
import { formatMinutesHuman, todayISOInTimezone } from '@/lib/time'
import { useAuthStore } from '@/store/authStore'
import { useTimerStore } from '@/store/timerStore'
import { useUiStore } from '@/store/uiStore'
import type { DailyScheduleResponse, ScheduledActivity, TimetableVersion, YearCalendarResponse } from '@/types'

const MONTH_NAMES = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
]

export function TimetableManagerPage() {
  const navigate = useNavigate()
  const user = useAuthStore((s) => s.user)
  const { categories, refreshAll, setSelectedDashboardDate, syncMasterExcel } = useTimerStore()
  const pushToast = useUiStore((s) => s.pushToast)

  const todayIso = todayISOInTimezone(user?.timezone)
  const [view, setView] = useState<'year' | 'month' | 'week' | 'day' | 'timeline' | 'versions'>('year')
  const [yearNum, setYearNum] = useState(() => Number(todayIso.slice(0, 4)))
  const [monthNum, setMonthNum] = useState(() => Number(todayIso.slice(5, 7)))
  const [yearData, setYearData] = useState<YearCalendarResponse | null>(null)
  const [monthData, setMonthData] = useState<DailyScheduleResponse[]>([])
  const [weekData, setWeekData] = useState<DailyScheduleResponse[]>([])
  const [activities, setActivities] = useState<ScheduledActivity[]>([])
  const [versions, setVersions] = useState<TimetableVersion[]>([])
  const [selectedDayIndex, setSelectedDayIndex] = useState(0)
  const [editorOpen, setEditorOpen] = useState(false)
  const [editingActivity, setEditingActivity] = useState<ScheduledActivity | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<ScheduledActivity | null>(null)
  const [deleteApplyFrom, setDeleteApplyFrom] = useState(todayIso)
  const [restoreTarget, setRestoreTarget] = useState<TimetableVersion | null>(null)

  const loadBaseData = async () => {
    const [wk, acts, vers, yr] = await Promise.all([
      apiRequest<DailyScheduleResponse[]>('/timetable/week'),
      apiRequest<ScheduledActivity[]>('/timetable/activities'),
      apiRequest<TimetableVersion[]>('/timetable/versions'),
      apiRequest<YearCalendarResponse>(`/timetable/year?year=${yearNum}`),
    ])
    setWeekData(wk)
    setActivities(acts)
    setVersions(vers)
    setYearData(yr)
  }

  const loadMonthData = async (y: number, m: number) => {
    const res = await apiRequest<DailyScheduleResponse[]>(`/timetable/month?year=${y}&month=${m}`)
    setMonthData(res)
  }

  useEffect(() => {
    loadBaseData()
  }, [yearNum])

  useEffect(() => {
    if (view === 'month') {
      loadMonthData(yearNum, monthNum)
    }
  }, [view, yearNum, monthNum])

  const jumpToDateOnDashboard = async (isoDate: string) => {
    setSelectedDashboardDate(isoDate)
    await refreshAll(isoDate)
    navigate('/')
  }

  const handleSaveActivity = async (values: ActivityFormValues) => {
    if (editingActivity) {
      await apiRequest(`/timetable/activities/${editingActivity.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          schedule_date: values.schedule_date || null,
          day_of_week: values.day_of_week,
          activity_name: values.activity_name,
          category_id: values.category_id,
          start_time: values.start_time,
          end_time: values.end_time,
          priority: values.priority,
          expected_output: values.expected_output || null,
          description: values.description || null,
          recurrence_rule: values.recurrence_rule,
          notes: values.notes || null,
          apply_from: values.apply_from,
        }),
      })
      pushToast({ title: 'Activity updated', variant: 'success' })
    } else {
      await apiRequest('/timetable/activities', {
        method: 'POST',
        body: JSON.stringify({
          schedule_date: values.schedule_date || null,
          day_of_week: values.day_of_week,
          activity_name: values.activity_name,
          category_id: values.category_id,
          start_time: values.start_time,
          end_time: values.end_time,
          priority: values.priority,
          expected_output: values.expected_output || null,
          description: values.description || null,
          recurrence_rule: values.recurrence_rule,
          notes: values.notes || null,
          effective_from: values.apply_from,
        }),
      })
      pushToast({ title: 'Activity added to timetable', variant: 'success' })
    }
    await loadBaseData()
    if (view === 'month') await loadMonthData(yearNum, monthNum)
    await refreshAll()
  }

  const handleDuplicate = async (act: ScheduledActivity) => {
    await apiRequest(`/timetable/activities/${act.id}/duplicate`, { method: 'POST' })
    pushToast({ title: `Duplicated ${act.activity_name}`, variant: 'info' })
    await loadBaseData()
    await refreshAll()
  }

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return
    await apiRequest(`/timetable/activities/${deleteTarget.id}?apply_from=${deleteApplyFrom}`, {
      method: 'DELETE',
    })
    pushToast({ title: 'Activity removed from future schedule', description: 'Historical logs preserved.', variant: 'info' })
    setDeleteTarget(null)
    await loadBaseData()
    await refreshAll()
  }

  const handleConfirmRestore = async () => {
    if (!restoreTarget) return
    await apiRequest(`/timetable/versions/${restoreTarget.id}/activate`, { method: 'POST' })
    pushToast({
      title: `Restored Version ${restoreTarget.version_number}`,
      description: `${restoreTarget.source_filename} is now active.`,
      variant: 'success',
    })
    setRestoreTarget(null)
    await loadBaseData()
    await refreshAll()
  }

  const daySchedule = weekData[selectedDayIndex]

  // Build lookup map for Year View
  const yearDaysByMonth: Record<number, typeof yearData extends null ? never : NonNullable<typeof yearData>['days']> = {}
  if (yearData) {
    for (const d of yearData.days) {
      const m = Number(d.schedule_date.slice(5, 7))
      if (!yearDaysByMonth[m]) yearDaysByMonth[m] = []
      yearDaysByMonth[m].push(d)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Timetable Manager & Full-Year Calendar</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Browse any month or date across the full year, inspect imported Excel versions, or replace via Excel.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            onClick={() => downloadFileFromApi('/timetable/master/download', 'master_timetable.xlsx')}
          >
            <Download className="h-4 w-4" />
            Download Master Excel
          </Button>
          <Button
            variant="secondary"
            onClick={async () => {
              await syncMasterExcel(false)
              await loadBaseData()
            }}
          >
            <RefreshCw className="h-4 w-4" />
            Sync Master Excel
          </Button>
          <Button
            onClick={() => {
              setEditingActivity(null)
              setEditorOpen(true)
            }}
          >
            <Plus className="h-4 w-4" />
            Add Activity
          </Button>
        </div>
      </div>

      {/* View Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {(
            [
              ['year', 'Full-Year Calendar'],
              ['month', 'Monthly View'],
              ['week', 'Week View'],
              ['day', 'Daily View'],
              ['timeline', 'All Rows'],
              ['versions', `Versions (${versions.length})`],
            ] as const
          ).map(([k, label]) => (
            <Button key={k} size="sm" variant={view === k ? 'primary' : 'secondary'} onClick={() => setView(k)}>
              {label}
            </Button>
          ))}
        </div>

        {(view === 'year' || view === 'month') && (
          <div className="flex items-center gap-2">
            <Button size="sm" variant="outline" onClick={() => setYearNum((y) => y - 1)}>
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <span className="font-mono font-bold text-slate-900 dark:text-white px-2">{yearNum}</span>
            <Button size="sm" variant="outline" onClick={() => setYearNum((y) => y + 1)}>
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        )}
      </div>

      {/* Full-Year 12-Month Calendar */}
      {view === 'year' && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {MONTH_NAMES.map((mName, idx) => {
            const mNum = idx + 1
            const days = yearDaysByMonth[mNum] || []
            const firstWeekdayOffset = days[0] ? (new Date(`${days[0].schedule_date}T00:00:00`).getDay() + 6) % 7 : 0
            const totalScheduledInMonth = days.reduce((acc, d) => acc + d.activity_count, 0)
            return (
              <Card key={mName} className="p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <button
                    onClick={() => {
                      setMonthNum(mNum)
                      setView('month')
                    }}
                    className="font-semibold text-slate-900 dark:text-white hover:text-blue-300 transition flex items-center gap-1.5"
                  >
                    <Calendar className="h-4 w-4 text-teal-600 dark:text-blue-400" />
                    {mName} {yearNum}
                  </button>
                  <Badge className="bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700">
                    {totalScheduledInMonth} tasks
                  </Badge>
                </div>

                <div className="grid grid-cols-7 gap-1 text-[10px] text-slate-500 text-center">
                  {['M', 'T', 'W', 'T', 'F', 'S', 'S'].map((d, i) => (
                    <div key={i}>{d}</div>
                  ))}
                </div>

                <div className="grid grid-cols-7 gap-1">
                  {Array.from({ length: firstWeekdayOffset }).map((_, i) => (
                    <div key={`pad-${i}`} />
                  ))}
                  {days.map((d) => {
                    const isToday = d.schedule_date === todayIso
                    const hasTasks = d.activity_count > 0
                    return (
                      <button
                        key={d.schedule_date}
                        onClick={() => jumpToDateOnDashboard(d.schedule_date)}
                        title={
                          hasTasks
                            ? `${d.schedule_date}: ${d.activity_count} task(s) — ${d.sample_titles.join(', ')}`
                            : `${d.schedule_date}: No activities scheduled`
                        }
                        className={`rounded-md py-1 text-[11px] font-mono transition border ${
                          isToday
                            ? 'border-teal-600 bg-teal-600 text-white font-bold dark:border-blue-400 dark:bg-blue-600'
                            : hasTasks
                              ? 'border-teal-200 bg-teal-50 text-teal-800 hover:bg-teal-100 dark:border-blue-500/30 dark:bg-blue-950/50 dark:text-blue-200 dark:hover:bg-blue-800/60'
                              : 'border-slate-200 bg-slate-50 text-slate-400 hover:text-slate-700 dark:border-slate-800/70 dark:bg-slate-900/40 dark:text-slate-500 dark:hover:text-slate-300'
                        }`}
                      >
                        {Number(d.schedule_date.slice(8))}
                      </button>
                    )
                  })}
                </div>
              </Card>
            )
          })}
        </div>
      )}

      {/* Monthly Calendar View */}
      {view === 'month' && (
        <Card className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              {MONTH_NAMES[monthNum - 1]} {yearNum}
            </h2>
            <div className="flex flex-wrap gap-1.5">
              {MONTH_NAMES.map((mn, i) => (
                <Button
                  key={mn}
                  size="sm"
                  variant={monthNum === i + 1 ? 'primary' : 'ghost'}
                  onClick={() => setMonthNum(i + 1)}
                >
                  {mn.slice(0, 3)}
                </Button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7 gap-2.5">
            {monthData.map((day) => (
              <div
                key={day.schedule_date}
                className={`rounded-xl border p-2.5 min-h-[120px] flex flex-col justify-between ${
                  day.schedule_date === todayIso
                    ? 'border-teal-400 bg-teal-50/70 dark:border-blue-500/60 dark:bg-blue-950/20'
                    : 'border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50'
                }`}
              >
                <div className="space-y-1.5">
                  <button
                    onClick={() => jumpToDateOnDashboard(day.schedule_date)}
                    className="w-full flex items-center justify-between text-xs font-semibold text-slate-800 dark:text-slate-200 hover:text-blue-300 border-b border-slate-200 dark:border-slate-800 pb-1"
                  >
                    <span>
                      {day.weekday.slice(0, 3)} {day.schedule_date.slice(8)}
                    </span>
                    <span className="text-[10px] text-slate-500 dark:text-slate-400">{day.items.length}</span>
                  </button>
                  {day.items.length === 0 ? (
                    <div className="text-[11px] text-slate-500 italic pt-2">No activities scheduled</div>
                  ) : (
                    <div className="space-y-1">
                      {day.items.slice(0, 4).map((item) => (
                        <div
                          key={item.activity.id}
                          onClick={() => jumpToDateOnDashboard(day.schedule_date)}
                          className="rounded px-1.5 py-1 text-[11px] cursor-pointer truncate border"
                          style={{
                            backgroundColor: `${item.activity.category_color}22`,
                            borderColor: `${item.activity.category_color}55`,
                          }}
                          title={`${item.activity.start_time}-${item.activity.end_time} ${item.activity.activity_name}`}
                        >
                          <span className="font-mono text-[10px] text-slate-600 dark:text-slate-300 mr-1">{item.activity.start_time}</span>
                          <span className="text-slate-900 dark:text-white">{item.activity.activity_name}</span>
                        </div>
                      ))}
                      {day.items.length > 4 && (
                        <div className="text-[10px] text-teal-700 dark:text-blue-300">+{day.items.length - 4} more</div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Week View */}
      {view === 'week' && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
          {weekData.map((day) => (
            <Card key={day.schedule_date} className="p-4 space-y-3">
              <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-2">
                <button
                  onClick={() => jumpToDateOnDashboard(day.schedule_date)}
                  className="text-left hover:text-blue-300"
                >
                  <div className="font-semibold text-slate-900 dark:text-white">{day.weekday}</div>
                  <div className="text-xs text-slate-500 dark:text-slate-400">{day.schedule_date}</div>
                </button>
                <Badge className="bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700">{day.items.length} tasks</Badge>
              </div>
              <div className="space-y-2">
                {day.items.map((item) => (
                  <div
                    key={item.activity.id}
                    className="rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 p-2.5 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-teal-700 dark:text-blue-300">
                        {item.activity.start_time}–{item.activity.end_time}
                      </span>
                      <div className="flex items-center gap-1">
                        <button
                          onClick={() => {
                            setEditingActivity(item.activity)
                            setEditorOpen(true)
                          }}
                          className="p-1 text-slate-500 dark:text-slate-400 hover:text-white"
                          title="Edit"
                        >
                          <Edit2 className="h-3 w-3" />
                        </button>
                        <button
                          onClick={() => handleDuplicate(item.activity)}
                          className="p-1 text-slate-500 dark:text-slate-400 hover:text-blue-300"
                          title="Duplicate"
                        >
                          <Copy className="h-3 w-3" />
                        </button>
                        <button
                          onClick={() => setDeleteTarget(item.activity)}
                          className="p-1 text-slate-500 dark:text-slate-400 hover:text-rose-400"
                          title="Delete"
                        >
                          <Trash2 className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                    <div className="font-semibold text-slate-900 dark:text-white truncate">{item.activity.activity_name}</div>
                    <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
                      <span>{item.activity.category_name_snapshot}</span>
                      <span>{item.activity.recurrence_rule}</span>
                    </div>
                  </div>
                ))}
                {day.items.length === 0 && (
                  <div className="text-xs text-slate-500 py-4 text-center">No activities scheduled</div>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Daily View */}
      {view === 'day' && (
        <Card className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {weekData.map((d, idx) => (
              <Button
                key={d.schedule_date}
                size="sm"
                variant={selectedDayIndex === idx ? 'primary' : 'outline'}
                onClick={() => setSelectedDayIndex(idx)}
              >
                {d.weekday.slice(0, 3)} ({d.schedule_date.slice(5)})
              </Button>
            ))}
          </div>
          {daySchedule && (
            <div className="space-y-2.5">
              {daySchedule.items.length === 0 ? (
                <div className="text-sm text-slate-500 dark:text-slate-400 py-6 text-center">No activities scheduled</div>
              ) : (
                daySchedule.items.map((item) => (
                  <div
                    key={item.activity.id}
                    className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 p-3.5"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs text-teal-700 dark:text-blue-300">
                          {item.activity.start_time}–{item.activity.end_time}
                        </span>
                        <span className="font-semibold text-slate-900 dark:text-white">{item.activity.activity_name}</span>
                        <Badge
                          style={{
                            backgroundColor: `${item.activity.category_color}22`,
                            borderColor: `${item.activity.category_color}55`,
                          }}
                          className="text-slate-800 dark:text-slate-200"
                        >
                          {item.activity.category_name_snapshot}
                        </Badge>
                      </div>
                      <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                        {formatMinutesHuman(item.activity.planned_duration_minutes)} • {item.activity.priority} •{' '}
                        {item.activity.recurrence_rule}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setEditingActivity(item.activity)
                          setEditorOpen(true)
                        }}
                      >
                        <Edit2 className="h-3.5 w-3.5" /> Edit
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => handleDuplicate(item.activity)}>
                        <Copy className="h-3.5 w-3.5" />
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => setDeleteTarget(item.activity)}>
                        <Trash2 className="h-3.5 w-3.5 text-rose-400" />
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}
        </Card>
      )}

      {/* All Imported Rows */}
      {view === 'timeline' && (
        <Card className="space-y-4">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">All Active Timetable Rows ({activities.length})</h2>
          <div className="relative pl-6 border-l-2 border-slate-200 dark:border-slate-800 space-y-3 max-h-[600px] overflow-y-auto">
            {activities.slice(0, 300).map((a) => (
              <div key={a.id} className="relative rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 p-3.5">
                <span
                  className="absolute -left-[31px] top-4 h-3 w-3 rounded-full border-2 border-[#090d16]"
                  style={{ backgroundColor: a.category_color }}
                />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-teal-700 dark:text-blue-300">
                      {a.schedule_date || a.day_of_week} • {a.start_time}–{a.end_time}
                    </span>
                    <span className="font-semibold text-slate-900 dark:text-white">{a.activity_name}</span>
                    <Badge className="bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700">{a.sheet_name}</Badge>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge className="bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700">{a.recurrence_rule}</Badge>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setEditingActivity(a)
                        setEditorOpen(true)
                      }}
                    >
                      <Edit2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
                {a.description && <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{a.description}</p>}
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Timetable Versions */}
      {view === 'versions' && (
        <Card className="space-y-3">
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-violet-400" />
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">Timetable Version History</h2>
          </div>
          {versions.map((v) => (
            <div
              key={v.id}
              className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 p-4"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold text-slate-900 dark:text-white">Version {v.version_number}: {v.timetable_name}</span>
                  <span className="text-xs font-mono text-slate-500 dark:text-slate-400">{v.source_filename}</span>
                  {v.is_active && (
                    <Badge className="bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30">Active</Badge>
                  )}
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  Uploaded: {new Date(v.uploaded_at).toLocaleString()} • {v.activity_count} activities •{' '}
                  {v.sheets_imported.length} sheet(s)
                </div>
              </div>
              <div className="flex items-center gap-2">
                {v.has_stored_file && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => downloadFileFromApi(`/timetable/versions/${v.id}/download`, v.source_filename)}
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download Excel
                  </Button>
                )}
                {!v.is_active && (
                  <Button size="sm" variant="secondary" onClick={() => setRestoreTarget(v)}>
                    <RotateCcw className="h-3.5 w-3.5" />
                    Restore
                  </Button>
                )}
              </div>
            </div>
          ))}
        </Card>
      )}

      <ActivityEditorModal
        open={editorOpen}
        onClose={() => setEditorOpen(false)}
        categories={categories}
        initial={editingActivity}
        onSave={handleSaveActivity}
      />

      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Remove Activity from Timetable"
        subtitle="Past tracking sessions and reports will never be deleted."
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Remove <span className="font-semibold text-slate-900 dark:text-white">{deleteTarget?.activity_name}</span>?
          </p>
          <div>
            <label className="block text-xs text-slate-500 dark:text-slate-400 mb-1">Apply Removal From Date</label>
            <Input
              type="date"
              value={deleteApplyFrom}
              onChange={(e) => setDeleteApplyFrom(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={handleDeleteConfirm}>
              Confirm Removal
            </Button>
          </div>
        </div>
      </Modal>

      <Modal
        open={Boolean(restoreTarget)}
        onClose={() => setRestoreTarget(null)}
        title="Restore Previous Timetable Version?"
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Restore <strong className="text-slate-900 dark:text-white">Version {restoreTarget?.version_number}</strong> (
            {restoreTarget?.source_filename}) as your active timetable? Historical tracking data remains intact.
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setRestoreTarget(null)}>
              Cancel
            </Button>
            <Button variant="primary" onClick={handleConfirmRestore}>
              Confirm Restore
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
