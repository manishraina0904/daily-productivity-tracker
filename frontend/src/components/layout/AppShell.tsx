import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import {
  BarChart3,
  BookOpen,
  CalendarDays,
  Clock,
  History,
  LayoutDashboard,
  Menu,
  Moon,
  Settings,
  Sparkles,
  Sun,
  Timer,
  Wifi,
  WifiOff,
  X,
} from 'lucide-react'
import { CompletionReportModal } from '@/components/stopwatch/CompletionReportModal'
import { NextTaskModal } from '@/components/stopwatch/NextTaskModal'
import { sendBrowserNotification } from '@/lib/notifications'
import { computeLiveElapsedSeconds, formatHMS } from '@/lib/time'
import { cn } from '@/lib/utils'
import { useAuthStore } from '@/store/authStore'
import { THEME_OPTIONS, useThemeStore } from '@/store/themeStore'
import { useTimerStore } from '@/store/timerStore'
import { useUiStore } from '@/store/uiStore'

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/schedule', label: "Today's Schedule", icon: Clock },
  { to: '/tracker', label: 'Live Stopwatch', icon: Timer },
  { to: '/timetable', label: 'Timetable Manager', icon: CalendarDays },
  { to: '/history', label: 'Task Journal', icon: History },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/reviews', label: 'Daily Reviews', icon: BookOpen },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function AppShell() {
  const { user } = useAuthStore()
  const { theme, setTheme } = useThemeStore()
  const {
    activeSession,
    todaySchedule,
    refreshAll,
    offlineQueueCount,
  } = useTimerStore()
  const { toasts, dismissToast, isOnline, setOnline, pushToast } = useUiStore()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [miniElapsed, setMiniElapsed] = useState(0)
  const notifiedKeys = useRef<Set<string>>(new Set())

  // Initial sync + online/offline + visibility listeners
  useEffect(() => {
    refreshAll()
    const onOnline = () => {
      setOnline(true)
      refreshAll()
    }
    const onOffline = () => setOnline(false)
    const onFocus = () => {
      if (navigator.onLine) refreshAll()
    }
    window.addEventListener('online', onOnline)
    window.addEventListener('offline', onOffline)
    window.addEventListener('focus', onFocus)

    const poll = setInterval(() => {
      if (navigator.onLine) refreshAll()
    }, 60000)

    return () => {
      window.removeEventListener('online', onOnline)
      window.removeEventListener('offline', onOffline)
      window.removeEventListener('focus', onFocus)
      clearInterval(poll)
    }
  }, [refreshAll, setOnline])

  // Mini header stopwatch tick + smart notifications
  useEffect(() => {
    const tick = () => {
      setMiniElapsed(computeLiveElapsedSeconds(activeSession))
    }
    tick()
    const id = setInterval(tick, 1000)
    return () => clearInterval(id)
  }, [activeSession])

  // Configurable local reminder engine (runs every 30s)
  useEffect(() => {
    if (!user) return
    const checkReminders = () => {
      const prefs = user.notification_preferences || {}
      const now = new Date()
      let hhmm = '00:00'
      try {
        hhmm = new Intl.DateTimeFormat('en-GB', {
          hour: '2-digit',
          minute: '2-digit',
          hour12: false,
          timeZone: user.timezone || undefined,
        }).format(now)
      } catch {
        hhmm = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`
      }
      const [curH, curM] = hhmm.split(':').map(Number)
      const curTotalMin = curH * 60 + curM

      // Duration exceeded check
      if (
        prefs.duration_exceeded !== false &&
        activeSession &&
        activeSession.status === 'running' &&
        activeSession.planned_duration_minutes
      ) {
        const elapsedMin = computeLiveElapsedSeconds(activeSession) / 60
        if (elapsedMin >= activeSession.planned_duration_minutes) {
          const key = `over-${activeSession.id}`
          if (!notifiedKeys.current.has(key)) {
            notifiedKeys.current.add(key)
            const msg = `${activeSession.activity_title} has reached its planned duration (${activeSession.planned_duration_minutes} min).`
            if (!prefs.browser_enabled || !sendBrowserNotification('Planned Duration Reached', msg)) {
              pushToast({ title: 'Planned Duration Reached', description: msg, variant: 'warning' })
            }
          }
        }
      }

      // Upcoming tasks check
      if (todaySchedule?.items) {
        const soonMin = Number(prefs.soon_minutes || 5)
        for (const item of todaySchedule.items) {
          if (item.status !== 'upcoming') continue
          const [sh, sm] = item.activity.start_time.split(':').map(Number)
          const startMin = sh * 60 + sm
          const diff = startMin - curTotalMin
          if (prefs.task_starting_soon !== false && diff > 0 && diff <= soonMin) {
            const key = `soon-${item.activity.id}-${item.schedule_date}`
            if (!notifiedKeys.current.has(key)) {
              notifiedKeys.current.add(key)
              const title = item.activity.is_break ? 'Break Starting Soon' : 'Scheduled Task Starting Soon'
              const msg = `${item.activity.activity_name} starts at ${item.activity.start_time}.`
              if (!prefs.browser_enabled || !sendBrowserNotification(title, msg)) {
                pushToast({ title, description: msg, variant: 'info' })
              }
            }
          }
          if (prefs.task_start_time !== false && diff === 0) {
            const key = `start-${item.activity.id}-${item.schedule_date}`
            if (!notifiedKeys.current.has(key)) {
              notifiedKeys.current.add(key)
              const title = item.activity.is_break ? 'Break Time' : 'Time to Start Activity'
              const msg = `${item.activity.activity_name} is scheduled now (${item.activity.start_time}–${item.activity.end_time}).`
              if (!prefs.browser_enabled || !sendBrowserNotification(title, msg)) {
                pushToast({ title, description: msg, variant: 'info' })
              }
            }
          }
        }
      }

      // Daily review reminder
      if (prefs.daily_review_reminder !== false && prefs.daily_review_time === hhmm) {
        const key = `review-${todaySchedule?.schedule_date || hhmm}`
        if (!notifiedKeys.current.has(key)) {
          notifiedKeys.current.add(key)
          const msg = 'Time to wrap up and complete your Daily Review.'
          if (!prefs.browser_enabled || !sendBrowserNotification('Daily Review Reminder', msg)) {
            pushToast({ title: 'Daily Review Reminder', description: msg, variant: 'info' })
          }
        }
      }
    }

    const interval = setInterval(checkReminders, 30000)
    return () => clearInterval(interval)
  }, [user, activeSession, todaySchedule, pushToast])

  return (
    <div className="min-h-screen flex bg-[var(--pos-bg)] text-slate-900 dark:text-zinc-100">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:flex-col lg:w-64 border-r border-slate-800/40 dark:border-white/[0.06] bg-[var(--pos-sidebar)] text-zinc-100 shrink-0">
        <div className="px-5 py-5 border-b border-white/[0.08] flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-b from-teal-500 to-teal-700 [html[data-theme='noir-brass']_&]:from-[#f0ca7d] [html[data-theme='noir-brass']_&]:to-[#b8802a] [html[data-theme='cyber-jade']_&]:from-emerald-400 [html[data-theme='cyber-jade']_&]:to-emerald-700 border border-white/20 flex items-center justify-center shadow-lg">
            <Timer className="h-5 w-5 text-white [html[data-theme='noir-brass']_&]:text-[#0b0c10] [html[data-theme='cyber-jade']_&]:text-[#04100d]" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-white font-display">Productivity OS</div>
            <div className="text-[11px] text-amber-200/60 [html[data-theme='cyber-jade']_&]:text-emerald-300/60 [html[data-theme='executive-light']_&]:text-zinc-400">
              Executive Time Engine
            </div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all',
                  isActive
                    ? 'bg-gradient-to-r from-amber-500/[0.14] to-transparent text-[#f7dfb0] border border-amber-400/25 shadow-sm [&>svg]:text-[#f0ca7d] [html[data-theme="cyber-jade"]_&]:from-emerald-500/[0.16] [html[data-theme="cyber-jade"]_&]:text-emerald-100 [html[data-theme="cyber-jade"]_&]:border-emerald-400/25 [html[data-theme="cyber-jade"]_&>svg]:text-emerald-400 [html[data-theme="executive-light"]_&]:bg-white/[0.09] [html[data-theme="executive-light"]_&]:from-transparent [html[data-theme="executive-light"]_&]:text-white [html[data-theme="executive-light"]_&]:border-white/[0.12] [html[data-theme="executive-light"]_&>svg]:text-teal-400'
                    : 'text-zinc-400 hover:text-zinc-100 hover:bg-white/[0.05] border border-transparent'
                )
              }
            >
              <item.icon className="h-4 w-4 shrink-0" />
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-white/[0.08] space-y-3">
          <div className="flex items-center justify-between text-xs">
            <span className="text-zinc-200 font-medium truncate">{user?.name || 'Manish'}</span>
            <span
              className={cn(
                'inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] border',
                isOnline
                  ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/25'
                  : 'bg-amber-500/15 text-amber-300 border-amber-500/25'
              )}
            >
              {isOnline ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
              {isOnline ? 'Synced' : 'Offline'}
            </span>
          </div>
          {offlineQueueCount > 0 && (
            <div className="text-[11px] text-amber-300 bg-amber-500/10 border border-amber-500/30 rounded-lg px-2.5 py-1.5">
              {offlineQueueCount} offline event(s) pending sync
            </div>
          )}
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/75 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-72 max-w-[82vw] bg-[var(--pos-sidebar)] text-zinc-100 border-r border-white/[0.08] flex flex-col z-10">
            <div className="px-5 py-4 border-b border-white/[0.08] flex items-center justify-between">
              <span className="font-bold text-white font-display">Productivity OS</span>
              <button onClick={() => setMobileOpen(false)} className="p-1.5 rounded-lg text-zinc-400 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
              {NAV_ITEMS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === '/'}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    cn(
                      'flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium',
                      isActive ? 'bg-white/[0.09] text-white border border-white/[0.1]' : 'text-zinc-300'
                    )
                  }
                >
                  <item.icon className="h-4 w-4" />
                  {item.label}
                </NavLink>
              ))}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 pb-16 lg:pb-0">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 h-14 border-b border-slate-200/80 dark:border-white/[0.06] bg-[var(--pos-header)] backdrop-blur-xl px-4 lg:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-xl text-slate-700 hover:bg-slate-100 dark:text-zinc-300 dark:hover:bg-white/[0.06]"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-500 dark:text-zinc-400">
              <span className="h-1.5 w-1.5 rounded-full bg-teal-600 dark:bg-indigo-400" />
              <span>{user?.timezone}</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {/* Theme Switcher */}
            <div
              className="inline-flex items-center rounded-full border border-slate-200 bg-slate-100/80 p-0.5 dark:border-white/[0.08] dark:bg-white/[0.04]"
              role="group"
              aria-label="Select theme"
            >
              {THEME_OPTIONS.map((opt) => {
                const active = theme === opt.id
                const Icon = opt.id === 'noir-brass' ? Sparkles : opt.id === 'cyber-jade' ? Moon : Sun
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setTheme(opt.id)}
                    title={opt.label}
                    className={cn(
                      'inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium transition-all',
                      active
                        ? 'bg-white text-slate-900 shadow-sm dark:bg-amber-400/15 dark:text-amber-200 dark:border dark:border-amber-400/25 [html[data-theme="cyber-jade"]_&]:dark:bg-emerald-400/15 [html[data-theme="cyber-jade"]_&]:dark:text-emerald-200 [html[data-theme="cyber-jade"]_&]:dark:border-emerald-400/25'
                        : 'text-slate-500 hover:text-slate-900 dark:text-zinc-400 dark:hover:text-zinc-100'
                    )}
                  >
                    <Icon className="h-3 w-3" />
                    <span className="hidden md:inline">{opt.shortLabel}</span>
                  </button>
                )
              })}
            </div>

            {activeSession && (
              <NavLink
                to="/tracker"
                className="inline-flex items-center gap-2 rounded-full bg-teal-50 border border-teal-200 px-3 py-1 text-xs font-medium text-teal-800 hover:bg-teal-100 dark:bg-indigo-500/15 dark:border-indigo-400/30 dark:text-indigo-200 dark:hover:bg-indigo-500/25"
              >
                <span
                  className={cn(
                    'h-2 w-2 rounded-full',
                    activeSession.status === 'running' ? 'bg-teal-500 dark:bg-indigo-400 animate-pulse' : 'bg-amber-400'
                  )}
                />
                <span className="truncate max-w-[120px] sm:max-w-[200px]">{activeSession.activity_title}</span>
                <span className="font-mono font-semibold">{formatHMS(miniElapsed)}</span>
              </NavLink>
            )}
            <span
              className={cn(
                'lg:hidden inline-flex items-center gap-1 text-xs px-2 py-1 rounded-full',
                isOnline ? 'text-emerald-600 dark:text-emerald-400' : 'bg-amber-500/20 text-amber-600 dark:text-amber-300'
              )}
            >
              {isOnline ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-7 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>

      {/* Mobile Bottom Nav */}
      <nav className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-white/95 dark:bg-[var(--pos-sidebar)]/95 backdrop-blur-xl border-t border-slate-200 dark:border-white/[0.06] grid grid-cols-5 h-16">
        {[
          { to: '/', label: 'Home', icon: LayoutDashboard },
          { to: '/schedule', label: 'Today', icon: Clock },
          { to: '/tracker', label: 'Timer', icon: Timer },
          { to: '/history', label: 'Journal', icon: History },
          { to: '/analytics', label: 'Stats', icon: BarChart3 },
        ].map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            className={({ isActive }) =>
              cn(
                'flex flex-col items-center justify-center gap-1 text-[11px] font-medium',
                isActive ? 'text-teal-700 dark:text-indigo-400' : 'text-slate-500 dark:text-zinc-400'
              )
            }
          >
            <item.icon className="h-4 w-4" />
            {item.label}
          </NavLink>
        ))}
      </nav>

      {/* Toast Notifications */}
      <div className="fixed bottom-20 lg:bottom-5 right-4 z-50 space-y-2 max-w-sm w-[calc(100%-2rem)]">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={cn(
              'rounded-xl border px-4 py-3 shadow-xl backdrop-blur-md flex items-start justify-between gap-3 text-sm',
              t.variant === 'error'
                ? 'bg-rose-950/90 border-rose-500/40 text-rose-100'
                : t.variant === 'warning'
                  ? 'bg-amber-950/90 border-amber-500/40 text-amber-100'
                  : t.variant === 'success'
                    ? 'bg-emerald-950/90 border-emerald-500/40 text-emerald-100'
                    : 'bg-slate-900/95 border-slate-700 text-slate-100'
            )}
          >
            <div>
              <div className="font-semibold text-xs">{t.title}</div>
              {t.description && <div className="text-xs opacity-85 mt-0.5">{t.description}</div>}
            </div>
            <button onClick={() => dismissToast(t.id)} className="text-slate-400 hover:text-white">
              <X className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>

      {/* Global Completion Report & Next Task Modals */}
      <CompletionReportModal />
      <NextTaskModal />
    </div>
  )
}
