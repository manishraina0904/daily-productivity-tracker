import { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Download, FileSpreadsheet } from 'lucide-react'
import { Button, Card, Input, Select } from '@/components/ui/primitives'
import { apiRequest, downloadFileFromApi } from '@/lib/api'
import { todayISOInTimezone } from '@/lib/time'
import { useAuthStore } from '@/store/authStore'
import { useThemeStore } from '@/store/themeStore'
import { useTimerStore } from '@/store/timerStore'
import type { AnalyticsResponse } from '@/types'

function shiftDate(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00`)
  d.setDate(d.getDate() + days)
  return d.toISOString().slice(0, 10)
}

export function AnalyticsPage() {
  const user = useAuthStore((s) => s.user)
  const theme = useThemeStore((s) => s.theme)
  const isLight = theme === 'executive-light'
  const gridStroke = isLight ? '#e2e8f0' : '#1e293b'
  const axisStroke = isLight ? '#64748b' : '#94a3b8'
  const tooltipStyle = isLight
    ? { backgroundColor: '#ffffff', borderColor: '#cbd5e1', borderRadius: 12, color: '#0f172a' }
    : { backgroundColor: '#11141d', borderColor: '#334155', borderRadius: 12, color: '#f8fafc' }
  const categories = useTimerStore((s) => s.categories)
  const today = todayISOInTimezone(user?.timezone)

  const [startDate, setStartDate] = useState(() => shiftDate(today, -13))
  const [endDate, setEndDate] = useState(today)
  const [categoryId, setCategoryId] = useState('')
  const [data, setData] = useState<AnalyticsResponse | null>(null)

  useEffect(() => {
    const params = new URLSearchParams({ start_date: startDate, end_date: endDate })
    if (categoryId) params.set('category_id', categoryId)
    apiRequest<AnalyticsResponse>(`/analytics?${params.toString()}`).then(setData)
  }, [startDate, endDate, categoryId])

  const s = data?.summary

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Productivity Analytics</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Clear separation of scheduled time, tracked active time, paused time, and untracked scheduled gaps.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              downloadFileFromApi(
                `/exports/csv?start_date=${startDate}&end_date=${endDate}`,
                `sessions_${startDate}_to_${endDate}.csv`
              )
            }
          >
            <Download className="h-4 w-4" />
            CSV
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              downloadFileFromApi(
                `/exports/excel?start_date=${startDate}&end_date=${endDate}`,
                `productivity_report_${startDate}_to_${endDate}.xlsx`
              )
            }
          >
            <FileSpreadsheet className="h-4 w-4" />
            Excel Workbook
          </Button>
        </div>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-[11px] text-slate-500 dark:text-slate-400 mb-1">From</label>
            <Input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="w-40" />
          </div>
          <div>
            <label className="block text-[11px] text-slate-500 dark:text-slate-400 mb-1">To</label>
            <Input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="w-40" />
          </div>
          <div>
            <label className="block text-[11px] text-slate-500 dark:text-slate-400 mb-1">Category Filter</label>
            <Select value={categoryId} onChange={(e) => setCategoryId(e.target.value)} className="w-52">
              <option value="">All Categories</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </div>
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" onClick={() => { setStartDate(today); setEndDate(today) }}>
              Today
            </Button>
            <Button size="sm" variant="secondary" onClick={() => { setStartDate(shiftDate(today, -6)); setEndDate(today) }}>
              7 Days
            </Button>
            <Button size="sm" variant="secondary" onClick={() => { setStartDate(shiftDate(today, -29)); setEndDate(today) }}>
              30 Days
            </Button>
          </div>
        </div>
      </Card>

      {/* Key Metrics */}
      {s && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-6 gap-4">
            <Card className="p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Productivity %</div>
              <div className="text-2xl font-bold text-teal-700 dark:text-blue-300 mt-1">{s.productivity_percentage}%</div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                Active: {s.total_productive_hours}h / {s.effective_planned_hours}h
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Scheduled vs Break</div>
              <div className="text-2xl font-bold text-slate-900 dark:text-white mt-1">{s.total_planned_hours}h</div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                Break: {s.total_break_hours}h • Paused: {s.total_paused_hours}h
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Completed / Partial</div>
              <div className="text-2xl font-bold text-emerald-700 dark:text-emerald-300 mt-1">
                {s.total_completed_tasks} <span className="text-sm text-cyan-300">(+{s.total_partially_completed_tasks}p)</span>
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                Completion: {s.scheduled_task_completion_rate}%
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Missed Tasks</div>
              <div className="text-2xl font-bold text-rose-700 dark:text-rose-300 mt-1">{s.total_missed_tasks}</div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                Out of {s.total_scheduled_tasks} scheduled
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Leave / Holidays</div>
              <div className="text-2xl font-bold text-teal-700 dark:text-indigo-300 mt-1">
                {s.total_leave_days + s.total_holiday_days}
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                {s.total_leave_exempt_tasks} leave-exempt tasks
              </div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Consistency</div>
              <div className="text-2xl font-bold text-indigo-700 dark:text-violet-300 mt-1">{s.tracking_consistency_rate}%</div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                Avg rating: {s.average_self_rating ?? '—'}/5
              </div>
            </Card>
          </div>

          {/* Domain Focus Breakdown */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card className="p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Project Development Hours</div>
              <div className="text-xl font-bold text-slate-900 dark:text-white mt-1">{s.project_hours}h</div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Learning & Courses Hours</div>
              <div className="text-xl font-bold text-slate-900 dark:text-white mt-1">{s.learning_hours}h</div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-slate-500 dark:text-slate-400">Job Search & HR Outreach Hours</div>
              <div className="text-xl font-bold text-slate-900 dark:text-white mt-1">{s.job_search_hours}h</div>
            </Card>
          </div>
        </>
      )}

      {/* Charts Grid */}
      {data && (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <Card>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white mb-4">Planned vs Tracked Active vs Paused Hours</h2>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.daily_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
                  <XAxis dataKey="date" stroke={axisStroke} fontSize={11} tickFormatter={(v) => String(v).slice(5)} />
                  <YAxis stroke={axisStroke} fontSize={11} unit="h" />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend />
                  <Bar dataKey="planned_hours" name="Planned (h)" fill={isLight ? '#94a3b8' : '#475569'} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="productive_hours" name="Productive Active (h)" fill="#0d9488" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="paused_hours" name="Paused (h)" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white mb-4">Daily Completion Rate & Productive Hours Trend</h2>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.daily_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
                  <XAxis dataKey="date" stroke={axisStroke} fontSize={11} tickFormatter={(v) => String(v).slice(5)} />
                  <YAxis yAxisId="left" stroke={axisStroke} fontSize={11} unit="h" />
                  <YAxis yAxisId="right" orientation="right" stroke={axisStroke} fontSize={11} unit="%" domain={[0, 100]} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend />
                  <Line
                    yAxisId="left"
                    type="monotone"
                    dataKey="productive_hours"
                    name="Productive Hours"
                    stroke="#6366f1"
                    strokeWidth={2}
                    dot={{ r: 3 }}
                  />
                  <Line
                    yAxisId="right"
                    type="monotone"
                    dataKey="completion_rate"
                    name="Task Completion %"
                    stroke="#10b981"
                    strokeWidth={2}
                    dot={{ r: 3 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white mb-4">Time Distribution by Category</h2>
            {data.category_distribution.length === 0 ? (
              <div className="h-64 flex items-center justify-center text-sm text-slate-500 dark:text-slate-400">
                No tracked sessions in selected date range.
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={data.category_distribution}
                        dataKey="active_hours"
                        nameKey="category"
                        innerRadius={52}
                        outerRadius={88}
                        paddingAngle={3}
                      >
                        {data.category_distribution.map((entry) => (
                          <Cell key={entry.category} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={tooltipStyle} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <div className="space-y-2 text-xs">
                  {data.category_distribution.map((c) => (
                    <div key={c.category} className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-2 truncate">
                        <span className="h-2.5 w-2.5 rounded-full shrink-0" style={{ backgroundColor: c.color }} />
                        <span className="text-slate-800 dark:text-slate-200 truncate">{c.category}</span>
                      </span>
                      <span className="font-mono text-slate-600 dark:text-slate-300 shrink-0">
                        {c.active_hours}h ({c.percentage_of_tracked}%)
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </Card>

          {/* Activity Heatmap Grid */}
          <Card>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white mb-2">Daily Activity Intensity Heatmap</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">Color intensity reflects tracked active hours per day.</p>
            <div className="grid grid-cols-7 gap-2">
              {data.daily_series.map((d) => {
                const hrs = d.tracked_active_hours
                const bg = d.is_leave_day
                  ? 'bg-indigo-100 border-indigo-300 dark:bg-indigo-950/80 dark:border-indigo-500/40'
                  : hrs === 0
                    ? 'bg-slate-100 dark:bg-slate-800/70'
                    : hrs < 2
                      ? 'bg-teal-100 dark:bg-blue-900/70'
                      : hrs < 4
                        ? 'bg-teal-200 dark:bg-blue-700/80'
                        : hrs < 6
                          ? 'bg-teal-400/60 dark:bg-blue-500'
                          : 'bg-teal-600 text-white dark:bg-violet-500'
                return (
                  <div
                    key={d.date}
                    title={`${d.date}: ${d.is_leave_day ? `Leave (${d.leave_type})` : `${d.tracked_active_hours}h active (${d.completed_tasks}/${d.scheduled_tasks} tasks, ${d.missed_tasks} missed)`}`}
                    className={`rounded-lg p-2 text-center border border-slate-200 dark:border-slate-800 ${bg}`}
                  >
                    <div className="text-[10px] text-slate-800 dark:text-slate-200 font-mono">{d.date.slice(8)}</div>
                    <div className="text-[10px] font-semibold text-slate-900 dark:text-white">{d.is_leave_day ? 'LV' : `${hrs}h`}</div>
                  </div>
                )
              })}
            </div>
          </Card>

          {/* Task-Wise Performance */}
          <Card className="xl:col-span-2">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white mb-4">Task-Wise Performance</h2>
            {data.task_wise_performance.length === 0 ? (
              <div className="text-sm text-slate-500 dark:text-slate-400">No scheduled tasks in selected date range.</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400">
                      <th className="py-2 pr-3">Activity</th>
                      <th className="py-2 pr-3">Category</th>
                      <th className="py-2 pr-3">Occurrences</th>
                      <th className="py-2 pr-3">Completed</th>
                      <th className="py-2 pr-3">Partial</th>
                      <th className="py-2 pr-3">Missed</th>
                      <th className="py-2 pr-3">Planned vs Tracked</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {data.task_wise_performance.slice(0, 25).map((tp) => (
                      <tr key={tp.activity_name}>
                        <td className="py-2 pr-3 font-medium text-slate-900 dark:text-white">{tp.activity_name}</td>
                        <td className="py-2 pr-3 text-slate-500 dark:text-slate-400">{tp.category}</td>
                        <td className="py-2 pr-3 text-slate-600 dark:text-slate-300">{tp.occurrences}</td>
                        <td className="py-2 pr-3 text-emerald-700 dark:text-emerald-300">{tp.completed}</td>
                        <td className="py-2 pr-3 text-cyan-300">{tp.partially_completed}</td>
                        <td className="py-2 pr-3 text-rose-700 dark:text-rose-300">{tp.missed}</td>
                        <td className="py-2 pr-3 font-mono text-slate-800 dark:text-slate-200">
                          {tp.planned_minutes}m / {tp.tracked_minutes}m
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  )
}
