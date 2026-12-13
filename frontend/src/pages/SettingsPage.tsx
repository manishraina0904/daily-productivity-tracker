import { useEffect, useState } from 'react'
import {
  Bell,
  CalendarOff,
  Database,
  Download,
  FileSpreadsheet,
  History,
  Palette,
  Plus,
  RefreshCw,
  RotateCcw,
  Save,
  Smartphone,
  Trash2,
  User as UserIcon,
} from 'lucide-react'
import { Badge, Button, Card, Input, Modal } from '@/components/ui/primitives'
import { apiRequest, downloadFileFromApi } from '@/lib/api'
import { requestBrowserNotificationPermission } from '@/lib/notifications'
import { useAuthStore } from '@/store/authStore'
import { useTimerStore } from '@/store/timerStore'
import { useUiStore } from '@/store/uiStore'
import type { LeaveRecord, TimetableVersion } from '@/types'

export function SettingsPage() {
  const { user, updateProfile } = useAuthStore()
  const { categories, activeTimetableVersion, refreshAll, syncMasterExcel, removeLeaveDay } = useTimerStore()
  const pushToast = useUiStore((s) => s.pushToast)

  const [name, setName] = useState(user?.name || '')
  const [timezone, setTimezone] = useState(user?.timezone || 'UTC')
  const [prefs, setPrefs] = useState(user?.notification_preferences || {})
  const [versions, setVersions] = useState<TimetableVersion[]>([])
  const [leaves, setLeaves] = useState<LeaveRecord[]>([])
  const [restoreTarget, setRestoreTarget] = useState<TimetableVersion | null>(null)
  const [syncing, setSyncing] = useState(false)

  const [newCatName, setNewCatName] = useState('')
  const [newCatColor, setNewCatColor] = useState('#3b82f6')
  const [newCatBreak, setNewCatBreak] = useState(false)

  const loadConfigData = async () => {
    const [vers, lvs] = await Promise.all([
      apiRequest<TimetableVersion[]>('/timetable/versions'),
      apiRequest<LeaveRecord[]>('/leave'),
    ])
    setVersions(vers)
    setLeaves(lvs)
  }

  useEffect(() => {
    loadConfigData()
  }, [activeTimetableVersion?.id])

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault()
    await updateProfile({ name, timezone, notification_preferences: prefs })
    await refreshAll()
    pushToast({ title: 'Settings saved', variant: 'success' })
  }

  const enableBrowserNotif = async () => {
    const perm = await requestBrowserNotificationPermission()
    if (perm === 'granted') {
      const next = { ...prefs, browser_enabled: true }
      setPrefs(next)
      await updateProfile({ notification_preferences: next })
      pushToast({ title: 'Browser notifications enabled', variant: 'success' })
    } else {
      pushToast({
        title: 'Browser notification permission not granted',
        description: 'In-app reminders remain active automatically.',
        variant: 'info',
      })
    }
  }

  const addCategory = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!newCatName.trim()) return
    await apiRequest('/categories', {
      method: 'POST',
      body: JSON.stringify({ name: newCatName.trim(), color: newCatColor, is_break: newCatBreak }),
    })
    setNewCatName('')
    setNewCatBreak(false)
    await refreshAll()
    pushToast({ title: 'Category created', variant: 'success' })
  }

  const deleteCategory = async (id: number) => {
    await apiRequest(`/categories/${id}`, { method: 'DELETE' })
    await refreshAll()
    pushToast({ title: 'Category deleted', variant: 'info' })
  }

  const confirmRestore = async () => {
    if (!restoreTarget) return
    await apiRequest(`/timetable/versions/${restoreTarget.id}/activate`, { method: 'POST' })
    pushToast({
      title: `Restored Version ${restoreTarget.version_number}`,
      description: `${restoreTarget.source_filename} is now your active timetable.`,
      variant: 'success',
    })
    setRestoreTarget(null)
    await refreshAll()
    await loadConfigData()
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Settings, Master Excel & Backups</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Your timetable is synchronized automatically from <code className="text-teal-700 dark:text-blue-300">backend/data/master_timetable.xlsx</code>.
        </p>
      </div>

      {/* Master Excel Timetable Configuration & Backup Section */}
      <Card className="space-y-5 border-blue-500/30">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="h-5 w-5 text-teal-600 dark:text-blue-400" />
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">Master Excel Timetable Configuration</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Edit <code>backend/data/master_timetable.xlsx</code> in VS Code and deploy; changes sync automatically without overwriting history.
              </p>
            </div>
          </div>
          <Button
            variant="primary"
            disabled={syncing}
            onClick={async () => {
              setSyncing(true)
              try {
                await syncMasterExcel(false)
                await loadConfigData()
              } finally {
                setSyncing(false)
              }
            }}
          >
            <RefreshCw className={`h-4 w-4 ${syncing ? 'animate-spin' : ''}`} />
            Sync Master Excel Now
          </Button>
        </div>

        {activeTimetableVersion && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
              <div className="rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 p-3">
                <div className="text-slate-500 dark:text-slate-400">Active Timetable</div>
                <div className="font-semibold text-slate-900 dark:text-white text-sm mt-0.5">{activeTimetableVersion.timetable_name}</div>
              </div>
              <div className="rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 p-3">
                <div className="text-slate-500 dark:text-slate-400">Source File & Hash</div>
                <div className="font-mono text-teal-700 dark:text-blue-300 mt-0.5 truncate">
                  {activeTimetableVersion.source_filename}{' '}
                  {activeTimetableVersion.file_hash ? `(${activeTimetableVersion.file_hash.slice(0, 8)})` : ''}
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 p-3">
                <div className="text-slate-500 dark:text-slate-400">Active Version</div>
                <div className="font-semibold text-emerald-700 dark:text-emerald-300 mt-0.5">
                  Version {activeTimetableVersion.version_number} (Active)
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 p-3">
                <div className="text-slate-500 dark:text-slate-400">Scheduled Activities</div>
                <div className="font-semibold text-slate-900 dark:text-white mt-0.5">
                  {activeTimetableVersion.activity_count} activities • {activeTimetableVersion.sheets_imported.length} sheet(s)
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 p-3">
                <div className="text-slate-500 dark:text-slate-400">Synced / Uploaded At</div>
                <div className="text-slate-800 dark:text-slate-200 mt-0.5">
                  {new Date(activeTimetableVersion.uploaded_at).toLocaleString()}
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 p-3">
                <div className="text-slate-500 dark:text-slate-400">Effective From</div>
                <div className="text-slate-800 dark:text-slate-200 mt-0.5">{activeTimetableVersion.effective_from}</div>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => downloadFileFromApi('/timetable/master/download', activeTimetableVersion.source_filename)}
              >
                <Download className="h-4 w-4" />
                Download Master Excel
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => downloadFileFromApi('/exports/backup', 'productivity_os_backup.json')}
              >
                <Database className="h-4 w-4" />
                Download Full Database Backup (JSON)
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => downloadFileFromApi('/exports/excel', 'productivity_report.xlsx')}
              >
                <FileSpreadsheet className="h-4 w-4" />
                Export Full Excel Report
              </Button>
            </div>
          </div>
        )}

        {/* Version History */}
        {versions.length > 0 && (
          <div className="space-y-2.5 pt-2 border-t border-slate-200 dark:border-slate-800">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300">
              <History className="h-3.5 w-3.5 text-violet-400" />
              Timetable Version History ({versions.length})
            </div>
            <div className="space-y-2">
              {versions.map((v) => (
                <div
                  key={v.id}
                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold text-slate-900 dark:text-white">Version {v.version_number}:</span>
                      <span className="text-slate-800 dark:text-slate-200">{v.timetable_name}</span>
                      <span className="font-mono text-slate-500 dark:text-slate-400">({v.source_filename})</span>
                      {v.is_active && (
                        <Badge className="bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30">Active</Badge>
                      )}
                    </div>
                    <div className="text-slate-500 dark:text-slate-400 mt-0.5">
                      Synced {new Date(v.uploaded_at).toLocaleString()} • Effective {v.effective_from} • {v.activity_count} activities
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {v.has_stored_file && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => downloadFileFromApi(`/timetable/versions/${v.id}/download`, v.source_filename)}
                      >
                        <Download className="h-3.5 w-3.5" />
                        Excel
                      </Button>
                    )}
                    {!v.is_active && (
                      <Button size="sm" variant="outline" onClick={() => setRestoreTarget(v)}>
                        <RotateCcw className="h-3.5 w-3.5" />
                        Restore
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </Card>

      {/* Leave & Holiday History */}
      <Card className="space-y-4">
        <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
          <CalendarOff className="h-4 w-4 text-teal-600 dark:text-indigo-400" />
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">Leave & Holiday History ({leaves.length})</h2>
        </div>
        {leaves.length === 0 ? (
          <p className="text-xs text-slate-500 dark:text-slate-400">
            No leave or holiday dates recorded. Mark a date as Leave or Holiday from Dashboard or Today's Schedule.
          </p>
        ) : (
          <div className="space-y-2">
            {leaves.map((lv) => (
              <div
                key={lv.id}
                className="flex items-center justify-between rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 px-3.5 py-2.5 text-xs"
              >
                <div>
                  <span className="font-mono font-bold text-slate-900 dark:text-white mr-2">{lv.leave_date}</span>
                  <Badge className="bg-indigo-500/15 text-teal-700 dark:text-indigo-300 border-indigo-500/30 mr-2">
                    {lv.leave_type}
                  </Badge>
                  <span className="text-slate-600 dark:text-slate-300">{lv.reason || 'No reason specified'}</span>
                </div>
                <button
                  onClick={async () => {
                    await removeLeaveDay(lv.leave_date)
                    await loadConfigData()
                  }}
                  className="p-1 text-slate-500 hover:text-rose-400"
                  title="Remove leave record"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Profile & Notifications */}
      <Card>
        <form onSubmit={saveProfile} className="space-y-5">
          <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
            <UserIcon className="h-4 w-4 text-teal-600 dark:text-blue-400" />
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">Profile & Timezone</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Display Name</label>
              <Input value={name} onChange={(e) => setName(e.target.value)} required />
            </div>
            <div>
              <label className="block text-xs text-slate-600 dark:text-slate-300 mb-1">Timezone (IANA e.g. Asia/Kolkata)</label>
              <Input value={timezone} onChange={(e) => setTimezone(e.target.value)} required />
            </div>
          </div>

          <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-3 pt-2">
            <Bell className="h-4 w-4 text-violet-400" />
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">Notifications & Reminders</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
            {[
              ['task_starting_soon', 'Scheduled task starting soon'],
              ['task_start_time', 'Scheduled task start time'],
              ['duration_exceeded', 'Planned duration exceeded alert'],
              ['break_reminders', 'Break start & end reminders'],
              ['daily_review_reminder', 'Daily review reminder'],
            ].map(([key, label]) => (
              <label key={key} className="flex items-center gap-2.5 text-slate-600 dark:text-slate-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={prefs[key as keyof typeof prefs] !== false}
                  onChange={(e) => setPrefs({ ...prefs, [key]: e.target.checked })}
                  className="rounded border-slate-600 bg-slate-100 dark:bg-slate-800"
                />
                {label}
              </label>
            ))}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <Button type="button" variant="outline" size="sm" onClick={enableBrowserNotif}>
              <Bell className="h-3.5 w-3.5" />
              {prefs.browser_enabled ? 'Browser Notifications Active' : 'Enable Browser Notifications'}
            </Button>
            <Button type="submit">
              <Save className="h-4 w-4" />
              Save Settings
            </Button>
          </div>
        </form>
      </Card>

      {/* Task Categories */}
      <Card className="space-y-4">
        <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
          <Palette className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">Task Categories ({categories.length})</h2>
        </div>

        <form onSubmit={addCategory} className="flex flex-wrap items-end gap-3">
          <div className="flex-1 min-w-[180px]">
            <label className="block text-xs text-slate-500 dark:text-slate-400 mb-1">New Category Name</label>
            <Input
              value={newCatName}
              onChange={(e) => setNewCatName(e.target.value)}
              placeholder="e.g., System Design"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-500 dark:text-slate-400 mb-1">Color</label>
            <input
              type="color"
              value={newCatColor}
              onChange={(e) => setNewCatColor(e.target.value)}
              className="h-10 w-14 rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 p-1 cursor-pointer"
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 h-10 cursor-pointer">
            <input
              type="checkbox"
              checked={newCatBreak}
              onChange={(e) => setNewCatBreak(e.target.checked)}
            />
            Break/Meal
          </label>
          <Button type="submit">
            <Plus className="h-4 w-4" />
            Add Category
          </Button>
        </form>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          {categories.map((c) => (
            <div
              key={c.id}
              className="flex items-center justify-between rounded-xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 px-3.5 py-2.5"
            >
              <div className="flex items-center gap-2.5">
                <span className="h-3.5 w-3.5 rounded-full" style={{ backgroundColor: c.color }} />
                <span className="text-sm font-medium text-slate-900 dark:text-white">{c.name}</span>
                {c.is_break && (
                  <Badge className="bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700">Break</Badge>
                )}
              </div>
              <button
                onClick={() => deleteCategory(c.id)}
                className="p-1 text-slate-500 hover:text-rose-400"
                title="Delete category"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      </Card>

      {/* PWA Mobile Install Info */}
      <Card className="flex items-start gap-3">
        <Smartphone className="h-5 w-5 text-teal-600 dark:text-blue-400 shrink-0 mt-0.5" />
        <div className="text-xs text-slate-600 dark:text-slate-300 space-y-1">
          <div className="font-semibold text-slate-900 dark:text-white">Installable Mobile & Desktop PWA</div>
          <p>
            Open this app in Chrome, Edge, or Android Chrome and select <strong>Install App / Add to Home Screen</strong>.
            The timestamp-backed stopwatch continues accurately across your laptop, phone, and tablet.
          </p>
        </div>
      </Card>

      {/* Confirm Restore Older Version Modal */}
      <Modal
        open={Boolean(restoreTarget)}
        onClose={() => setRestoreTarget(null)}
        title="Restore Previous Timetable Version?"
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Restore <strong className="text-slate-900 dark:text-white">Version {restoreTarget?.version_number}</strong> (
            {restoreTarget?.source_filename}) as your active timetable? Your current version and all historical tracking
            sessions remain preserved.
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setRestoreTarget(null)}>
              Cancel
            </Button>
            <Button variant="primary" onClick={confirmRestore}>
              Confirm Restore
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
