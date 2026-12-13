import { useEffect, useState } from 'react'
import { Download, Edit3, FileSpreadsheet, History, Search, Star } from 'lucide-react'
import { Badge, Button, Card, Input, Modal, Select, Textarea } from '@/components/ui/primitives'
import { apiRequest, downloadFileFromApi } from '@/lib/api'
import { formatHMS, formatMinutesHuman, formatTimestampLocal } from '@/lib/time'
import { useAuthStore } from '@/store/authStore'
import { useTimerStore } from '@/store/timerStore'
import { useUiStore } from '@/store/uiStore'
import type { AuditLog, CompletionReport, TrackingSession } from '@/types'

export function TaskHistoryPage() {
  const user = useAuthStore((s) => s.user)
  const categories = useTimerStore((s) => s.categories)
  const pushToast = useUiStore((s) => s.pushToast)

  const [sessions, setSessions] = useState<TrackingSession[]>([])
  const [search, setSearch] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [completionStatus, setCompletionStatus] = useState('')
  const [selected, setSelected] = useState<TrackingSession | null>(null)
  const [editingReport, setEditingReport] = useState<CompletionReport | null>(null)
  const [editAccomplished, setEditAccomplished] = useState('')
  const [editProblems, setEditProblems] = useState('')
  const [editRemaining, setEditRemaining] = useState('')
  const [editStatus, setEditStatus] = useState<CompletionReport['completion_status']>('Fully completed')
  const [editReason, setEditReason] = useState('')
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([])

  const loadHistory = async () => {
    const params = new URLSearchParams()
    if (search.trim()) params.set('search', search.trim())
    if (startDate) params.set('start_date', startDate)
    if (endDate) params.set('end_date', endDate)
    if (categoryId) params.set('category_id', categoryId)
    if (completionStatus) params.set('completion_status', completionStatus)
    const res = await apiRequest<TrackingSession[]>(`/sessions/history?${params.toString()}`)
    setSessions(res)
  }

  useEffect(() => {
    loadHistory()
  }, [startDate, endDate, categoryId, completionStatus])

  const openReportModal = async (s: TrackingSession) => {
    setSelected(s)
    if (s.completion_report) {
      const logs = await apiRequest<AuditLog[]>(`/reports/${s.completion_report.id}/audit`)
      setAuditLogs(logs)
    } else {
      setAuditLogs([])
    }
  }

  const startEditReport = (rep: CompletionReport) => {
    setEditingReport(rep)
    setEditAccomplished(rep.accomplished)
    setEditProblems(rep.problems || '')
    setEditRemaining(rep.remaining_work || '')
    setEditStatus(rep.completion_status)
    setEditReason('')
  }

  const saveReportEdit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editingReport) return
    await apiRequest(`/reports/${editingReport.id}`, {
      method: 'PATCH',
      body: JSON.stringify({
        accomplished: editAccomplished,
        problems: editProblems || null,
        remaining_work: editRemaining || null,
        completion_status: editStatus,
        edit_reason: editReason || 'Edited from Task Journal',
      }),
    })
    pushToast({ title: 'Report updated with audit log', variant: 'success' })
    setEditingReport(null)
    setSelected(null)
    await loadHistory()
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Task History & Daily Journal</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Complete immutable archive of every tracking session and completion report.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => downloadFileFromApi('/exports/csv', 'productivity_sessions.csv')}>
            <Download className="h-4 w-4" />
            Export CSV
          </Button>
          <Button variant="outline" size="sm" onClick={() => downloadFileFromApi('/exports/excel', 'productivity_report.xlsx')}>
            <FileSpreadsheet className="h-4 w-4" />
            Export Excel
          </Button>
        </div>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="relative lg:col-span-2 flex gap-2">
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && loadHistory()}
              placeholder="Search activity, deliverables, accomplishments..."
            />
            <Button variant="secondary" onClick={loadHistory}>
              <Search className="h-4 w-4" />
            </Button>
          </div>
          <Input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} title="Start date" />
          <Input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} title="End date" />
          <div className="grid grid-cols-2 gap-2">
            <Select value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
              <option value="">All Categories</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
            <Select value={completionStatus} onChange={(e) => setCompletionStatus(e.target.value)}>
              <option value="">All Status</option>
              <option value="Fully completed">Fully completed</option>
              <option value="Partially completed">Partially completed</option>
              <option value="Not completed">Not completed</option>
              <option value="Blocked">Blocked</option>
            </Select>
          </div>
        </div>
      </Card>

      {/* Session List */}
      <div className="space-y-3">
        {sessions.length === 0 ? (
          <Card className="text-center py-10 text-sm text-slate-500 dark:text-slate-400">
            No session records match your filters yet.
          </Card>
        ) : (
          sessions.map((s) => (
            <Card key={s.id} className="p-4 hover:border-slate-600/80 transition">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="space-y-1.5 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-slate-500 dark:text-slate-400">{s.schedule_date}</span>
                    <span className="font-semibold text-base text-slate-900 dark:text-white">{s.activity_title}</span>
                    <Badge
                      style={{
                        backgroundColor: `${s.category_color}22`,
                        borderColor: `${s.category_color}55`,
                      }}
                      className="text-slate-800 dark:text-slate-200"
                    >
                      {s.category_name}
                    </Badge>
                    {s.completion_report && (
                      <Badge className="bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30">
                        {s.completion_report.completion_status}
                      </Badge>
                    )}
                    {s.completion_report && (
                      <span className="inline-flex items-center gap-1 text-xs text-amber-700 dark:text-amber-300">
                        <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-600 dark:text-amber-400" />
                        {s.completion_report.productivity_rating}/5
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500 dark:text-slate-400">
                    <span>
                      Window: {formatTimestampLocal(s.started_at, user?.timezone)} –{' '}
                      {formatTimestampLocal(s.ended_at, user?.timezone)}
                    </span>
                    <span>
                      Active: <strong className="text-teal-700 dark:text-blue-300 font-mono">{formatHMS(s.current_elapsed_seconds)}</strong>
                    </span>
                    {s.planned_duration_minutes && (
                      <span>Planned: {formatMinutesHuman(s.planned_duration_minutes)}</span>
                    )}
                  </div>

                  {s.completion_report?.accomplished && (
                    <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2 pt-0.5">{s.completion_report.accomplished}</p>
                  )}
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <Button size="sm" variant="outline" onClick={() => openReportModal(s)}>
                    View Details
                  </Button>
                </div>
              </div>
            </Card>
          ))
        )}
      </div>

      {/* View Full Report + Audit History Modal */}
      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.activity_title || 'Session Details'}
        subtitle={selected ? `${selected.schedule_date} • ${selected.category_name}` : ''}
        maxWidth="max-w-2xl"
      >
        {selected && (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 rounded-xl bg-slate-50 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 p-3 text-xs">
              <div>
                <div className="text-slate-500 dark:text-slate-400">Active Time</div>
                <div className="font-mono font-bold text-teal-700 dark:text-blue-300 mt-0.5">{formatHMS(selected.current_elapsed_seconds)}</div>
              </div>
              <div>
                <div className="text-slate-500 dark:text-slate-400">Paused Time</div>
                <div className="font-mono text-slate-800 dark:text-slate-200 mt-0.5">{formatHMS(selected.total_paused_seconds)}</div>
              </div>
              <div>
                <div className="text-slate-500 dark:text-slate-400">Pauses</div>
                <div className="text-slate-800 dark:text-slate-200 mt-0.5">{selected.pause_count}</div>
              </div>
              <div>
                <div className="text-slate-500 dark:text-slate-400">Status</div>
                <div className="text-slate-800 dark:text-slate-200 mt-0.5">{selected.status}</div>
              </div>
            </div>

            {selected.completion_report ? (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold text-slate-900 dark:text-white">Completion Report</h3>
                  <Button size="sm" variant="outline" onClick={() => startEditReport(selected.completion_report!)}>
                    <Edit3 className="h-3.5 w-3.5" /> Edit Report
                  </Button>
                </div>
                <div className="rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 p-4 space-y-2.5 text-xs">
                  <div>
                    <span className="text-slate-500 dark:text-slate-400">Accomplished:</span>
                    <p className="text-slate-900 dark:text-slate-100 mt-0.5 whitespace-pre-wrap">{selected.completion_report.accomplished}</p>
                  </div>
                  {selected.completion_report.specific_work && (
                    <div>
                      <span className="text-slate-500 dark:text-slate-400">Specific work:</span>
                      <p className="text-slate-800 dark:text-slate-200 mt-0.5">{selected.completion_report.specific_work}</p>
                    </div>
                  )}
                  {selected.completion_report.deliverables && (
                    <div>
                      <span className="text-slate-500 dark:text-slate-400">Deliverables:</span>
                      <p className="text-slate-800 dark:text-slate-200 mt-0.5">{selected.completion_report.deliverables}</p>
                    </div>
                  )}
                  {selected.completion_report.problems && (
                    <div>
                      <span className="text-slate-500 dark:text-slate-400">Problems:</span>
                      <p className="text-amber-200 mt-0.5">{selected.completion_report.problems}</p>
                    </div>
                  )}
                  {selected.completion_report.remaining_work && (
                    <div>
                      <span className="text-slate-500 dark:text-slate-400">Remaining work:</span>
                      <p className="text-slate-800 dark:text-slate-200 mt-0.5">{selected.completion_report.remaining_work}</p>
                    </div>
                  )}
                  {selected.completion_report.next_session_plan && (
                    <div>
                      <span className="text-slate-500 dark:text-slate-400">Next session plan:</span>
                      <p className="text-slate-800 dark:text-slate-200 mt-0.5">{selected.completion_report.next_session_plan}</p>
                    </div>
                  )}
                  <div className="flex flex-wrap gap-4 pt-2 border-t border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300">
                    <span>Rating: {selected.completion_report.productivity_rating}/5</span>
                    <span>Distractions: {selected.completion_report.distractions}</span>
                  </div>
                </div>
              </div>
            ) : (
              <div className="text-xs text-slate-500 dark:text-slate-400">No completion report recorded for this session.</div>
            )}

            {auditLogs.length > 0 && (
              <div className="space-y-2 pt-2">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-600 dark:text-slate-300">
                  <History className="h-3.5 w-3.5 text-teal-600 dark:text-blue-400" />
                  Edit Audit Trail
                </div>
                {auditLogs.map((log) => (
                  <div key={log.id} className="rounded-lg bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-2.5 text-xs">
                    <div className="flex justify-between text-slate-500 dark:text-slate-400">
                      <span>{log.action}</span>
                      <span>{new Date(log.created_at).toLocaleString()}</span>
                    </div>
                    {log.reason && <div className="text-slate-800 dark:text-slate-200 mt-1">Reason: {log.reason}</div>}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Edit Report Modal */}
      <Modal
        open={Boolean(editingReport)}
        onClose={() => setEditingReport(null)}
        title="Edit Completion Report"
        subtitle="Edits are tracked in the report audit trail."
      >
        <form onSubmit={saveReportEdit} className="space-y-4">
          <div>
            <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Accomplished *</label>
            <Textarea rows={3} required value={editAccomplished} onChange={(e) => setEditAccomplished(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Completion Status</label>
            <Select
              value={editStatus}
              onChange={(e) => setEditStatus(e.target.value as CompletionReport['completion_status'])}
            >
              <option value="Fully completed">Fully completed</option>
              <option value="Partially completed">Partially completed</option>
              <option value="Not completed">Not completed</option>
              <option value="Blocked">Blocked</option>
            </Select>
          </div>
          <div>
            <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Problems</label>
            <Input value={editProblems} onChange={(e) => setEditProblems(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Remaining Work</label>
            <Input value={editRemaining} onChange={(e) => setEditRemaining(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Edit Reason *</label>
            <Input
              required
              value={editReason}
              onChange={(e) => setEditReason(e.target.value)}
              placeholder="Why are you updating this report?"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setEditingReport(null)}>
              Cancel
            </Button>
            <Button type="submit">Save Update</Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
