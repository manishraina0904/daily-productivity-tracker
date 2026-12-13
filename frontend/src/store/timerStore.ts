import { create } from 'zustand'
import { apiRequest, ApiError } from '@/lib/api'
import {
  clearOfflineQueue,
  enqueueOfflineEvent,
  getCachedActiveSession,
  getOfflineQueue,
  saveCachedActiveSession,
} from '@/lib/offlineQueue'
import { todayISOInTimezone } from '@/lib/time'
import { useAuthStore } from '@/store/authStore'
import { useUiStore } from '@/store/uiStore'
import type {
  Category,
  CompletionReport,
  DailyScheduleResponse,
  MasterSyncResult,
  SubmitReportResult,
  TimetableVersion,
  TrackingSession,
} from '@/types'

function newUuid(): string {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID()
  }
  return `sess-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`
}

interface TimerState {
  activeSession: TrackingSession | null
  activeTimetableVersion: TimetableVersion | null
  hasCheckedTimetable: boolean
  selectedDashboardDate: string | null
  todaySchedule: DailyScheduleResponse | null
  categories: Category[]
  isCompletionModalOpen: boolean
  pendingNextTaskResult: SubmitReportResult | null
  offlineQueueCount: number
  isSyncing: boolean

  setSelectedDashboardDate: (dt: string) => void
  setCompletionModalOpen: (open: boolean) => void
  clearPendingNextTask: () => void
  flushOfflineQueue: () => Promise<void>
  refreshAll: (targetDate?: string) => Promise<void>
  startSession: (params: {
    activity_id?: number | null
    activity_title?: string
    category_id?: number | null
    category_name?: string
    is_break?: boolean
    schedule_date?: string
  }) => Promise<TrackingSession | null>
  pauseActive: () => Promise<void>
  resumeActive: () => Promise<void>
  stopActive: () => Promise<void>
  cancelStopActive: () => Promise<void>
  discardActive: (notes?: string) => Promise<void>
  submitCompletionReport: (sessionId: number, payload: Omit<CompletionReport, 'id' | 'session_id' | 'submitted_at' | 'updated_at'>) => Promise<SubmitReportResult>
  skipActivity: (activityId: number, scheduleDate?: string, reason?: string) => Promise<void>
  syncMasterExcel: (force?: boolean) => Promise<MasterSyncResult>
  setLeaveDay: (leaveDate: string, leaveType: 'leave' | 'holiday', reason?: string) => Promise<void>
  removeLeaveDay: (leaveDate: string) => Promise<void>
  rescheduleActivity: (params: {
    activityId: number
    fromDate: string
    toDate: string
    newStartTime?: string
    newEndTime?: string
    reason?: string
  }) => Promise<void>
  setManualActivityStatus: (params: {
    activityId: number
    scheduleDate: string
    status: 'completed' | 'partially_completed' | 'missed' | 'skipped' | 'leave_exempt'
    reason?: string
  }) => Promise<void>
}

export const useTimerStore = create<TimerState>((set, get) => ({
  activeSession: getCachedActiveSession(),
  activeTimetableVersion: null,
  hasCheckedTimetable: false,
  selectedDashboardDate: null,
  todaySchedule: null,
  categories: [],
  isCompletionModalOpen: getCachedActiveSession()?.status === 'awaiting_report',
  pendingNextTaskResult: null,
  offlineQueueCount: getOfflineQueue().length,
  isSyncing: false,

  setSelectedDashboardDate: (dt) => set({ selectedDashboardDate: dt }),
  setCompletionModalOpen: (open) => set({ isCompletionModalOpen: open }),
  clearPendingNextTask: () => set({ pendingNextTaskResult: null }),

  flushOfflineQueue: async () => {
    const queue = getOfflineQueue()
    if (queue.length === 0 || !navigator.onLine) return
    try {
      const res = await apiRequest<{
        processed: number
        errors: string[]
        active_session: TrackingSession | null
      }>('/sessions/sync', {
        method: 'POST',
        body: JSON.stringify({ events: queue }),
      })
      clearOfflineQueue()
      saveCachedActiveSession(res.active_session)
      set({
        offlineQueueCount: 0,
        activeSession: res.active_session,
        isCompletionModalOpen: res.active_session?.status === 'awaiting_report',
      })
      if (res.processed > 0) {
        useUiStore.getState().pushToast({
          title: 'Offline tracking synced',
          description: `Synchronized ${res.processed} queued session event(s).`,
          variant: 'success',
        })
      }
    } catch {
      // keep queue for next retry
    }
  },

  refreshAll: async (targetDate) => {
    const userTz = useAuthStore.getState().user?.timezone
    const dateStr = targetDate || get().selectedDashboardDate || todayISOInTimezone(userTz)
    set({ isSyncing: true })
    try {
      await get().flushOfflineQueue()
      const [active, activeVer, schedule, cats] = await Promise.all([
        apiRequest<TrackingSession | null>('/sessions/active'),
        apiRequest<TimetableVersion | null>('/timetable/active'),
        apiRequest<DailyScheduleResponse>(`/timetable/daily?target_date=${dateStr}`),
        apiRequest<Category[]>('/categories'),
      ])
      saveCachedActiveSession(active)
      set({
        activeSession: active,
        activeTimetableVersion: activeVer,
        hasCheckedTimetable: true,
        todaySchedule: schedule,
        categories: cats,
        isCompletionModalOpen: active?.status === 'awaiting_report',
        isSyncing: false,
      })
    } catch (err) {
      set({ isSyncing: false, hasCheckedTimetable: true })
      if (!(err instanceof ApiError)) {
        const cached = getCachedActiveSession()
        if (cached) {
          set({ activeSession: cached })
        }
      }
    }
  },

  startSession: async (params) => {
    const userTz = useAuthStore.getState().user?.timezone
    const scheduleDate = params.schedule_date || todayISOInTimezone(userTz)
    const nowIso = new Date().toISOString()
    const clientUuid = newUuid()

    try {
      const session = await apiRequest<TrackingSession>('/sessions/start', {
        method: 'POST',
        body: JSON.stringify({
          ...params,
          schedule_date: scheduleDate,
          client_session_uuid: clientUuid,
          client_timestamp: nowIso,
        }),
      })
      saveCachedActiveSession(session)
      set({ activeSession: session, isCompletionModalOpen: false, pendingNextTaskResult: null })
      await get().refreshAll(scheduleDate)
      useUiStore.getState().pushToast({
        title: `Started: ${session.activity_title}`,
        description: 'Live stopwatch is now running.',
        variant: 'success',
      })
      return session
    } catch (err) {
      if (err instanceof ApiError) {
        useUiStore.getState().pushToast({
          title: 'Cannot start session',
          description: err.message,
          variant: 'error',
        })
        if (err.status === 409) {
          await get().refreshAll(scheduleDate)
        }
        return null
      }
      // Offline optimistic start
      enqueueOfflineEvent({
        action: 'start',
        client_session_uuid: clientUuid,
        timestamp: nowIso,
        activity_id: params.activity_id,
        schedule_date: scheduleDate,
        activity_title: params.activity_title,
        category_id: params.category_id,
        is_break: params.is_break,
      })
      const optimistic: TrackingSession = {
        id: -Date.now(),
        activity_id: params.activity_id ?? null,
        schedule_date: scheduleDate,
        activity_title: params.activity_title || 'Scheduled Activity',
        category_id: params.category_id ?? null,
        category_name: params.category_name || 'General',
        category_color: '#3b82f6',
        planned_start_time: null,
        planned_end_time: null,
        planned_duration_minutes: null,
        is_unscheduled: !params.activity_id,
        is_break: Boolean(params.is_break),
        started_at: nowIso,
        last_resumed_at: nowIso,
        ended_at: null,
        status: 'running',
        accumulated_active_seconds: 0,
        total_paused_seconds: 0,
        pause_count: 0,
        current_elapsed_seconds: 0,
        server_now: nowIso,
        events: [],
        completion_report: null,
      }
      ;(optimistic as TrackingSession & { _clientUuid?: string })._clientUuid = clientUuid
      saveCachedActiveSession(optimistic)
      set({
        activeSession: optimistic,
        offlineQueueCount: getOfflineQueue().length,
      })
      useUiStore.getState().pushToast({
        title: 'Offline mode: timer started locally',
        description: 'Session will automatically sync when internet reconnects.',
        variant: 'warning',
      })
      return optimistic
    }
  },

  pauseActive: async () => {
    const active = get().activeSession
    if (!active) return
    const nowIso = new Date().toISOString()
    try {
      const updated = await apiRequest<TrackingSession>(`/sessions/${active.id}/pause`, {
        method: 'POST',
        body: JSON.stringify({ client_timestamp: nowIso }),
      })
      saveCachedActiveSession(updated)
      set({ activeSession: updated })
      await get().refreshAll(updated.schedule_date)
    } catch (err) {
      if (err instanceof ApiError) {
        useUiStore.getState().pushToast({ title: 'Pause failed', description: err.message, variant: 'error' })
        return
      }
      const clientUuid = (active as TrackingSession & { _clientUuid?: string })._clientUuid || `sess-${active.id}`
      enqueueOfflineEvent({ action: 'pause', client_session_uuid: clientUuid, timestamp: nowIso })
      const delta = active.last_resumed_at
        ? Math.max(0, Math.floor((Date.now() - new Date(active.last_resumed_at).getTime()) / 1000))
        : 0
      const updated: TrackingSession = {
        ...active,
        status: 'paused',
        last_resumed_at: null,
        accumulated_active_seconds: active.accumulated_active_seconds + delta,
        pause_count: active.pause_count + 1,
      }
      saveCachedActiveSession(updated)
      set({ activeSession: updated, offlineQueueCount: getOfflineQueue().length })
    }
  },

  resumeActive: async () => {
    const active = get().activeSession
    if (!active) return
    const nowIso = new Date().toISOString()
    try {
      const updated = await apiRequest<TrackingSession>(`/sessions/${active.id}/resume`, {
        method: 'POST',
        body: JSON.stringify({ client_timestamp: nowIso }),
      })
      saveCachedActiveSession(updated)
      set({ activeSession: updated })
      await get().refreshAll(updated.schedule_date)
    } catch (err) {
      if (err instanceof ApiError) {
        useUiStore.getState().pushToast({ title: 'Resume failed', description: err.message, variant: 'error' })
        return
      }
      const clientUuid = (active as TrackingSession & { _clientUuid?: string })._clientUuid || `sess-${active.id}`
      enqueueOfflineEvent({ action: 'resume', client_session_uuid: clientUuid, timestamp: nowIso })
      const updated: TrackingSession = { ...active, status: 'running', last_resumed_at: nowIso }
      saveCachedActiveSession(updated)
      set({ activeSession: updated, offlineQueueCount: getOfflineQueue().length })
    }
  },

  stopActive: async () => {
    const active = get().activeSession
    if (!active) return
    const nowIso = new Date().toISOString()
    try {
      const updated = await apiRequest<TrackingSession>(`/sessions/${active.id}/stop`, {
        method: 'POST',
        body: JSON.stringify({ client_timestamp: nowIso }),
      })
      saveCachedActiveSession(updated)
      set({ activeSession: updated, isCompletionModalOpen: true })
    } catch (err) {
      if (err instanceof ApiError) {
        useUiStore.getState().pushToast({ title: 'Stop failed', description: err.message, variant: 'error' })
      } else {
        useUiStore.getState().pushToast({
          title: 'Cannot submit report offline',
          description: 'Reconnect to internet to stop and submit your completion report.',
          variant: 'warning',
        })
      }
    }
  },

  cancelStopActive: async () => {
    const active = get().activeSession
    if (!active) return
    const nowIso = new Date().toISOString()
    const updated = await apiRequest<TrackingSession>(`/sessions/${active.id}/cancel-stop`, {
      method: 'POST',
      body: JSON.stringify({ client_timestamp: nowIso }),
    })
    saveCachedActiveSession(updated)
    set({ activeSession: updated, isCompletionModalOpen: false })
    useUiStore.getState().pushToast({
      title: 'Returned to active session',
      description: `${updated.activity_title} timer resumed.`,
      variant: 'info',
    })
    await get().refreshAll(updated.schedule_date)
  },

  discardActive: async (notes) => {
    const active = get().activeSession
    if (!active) return
    const nowIso = new Date().toISOString()
    await apiRequest<TrackingSession>(`/sessions/${active.id}/discard`, {
      method: 'POST',
      body: JSON.stringify({ client_timestamp: nowIso, notes }),
    })
    saveCachedActiveSession(null)
    set({ activeSession: null, isCompletionModalOpen: false })
    useUiStore.getState().pushToast({
      title: 'Session discarded',
      description: 'Active session was discarded.',
      variant: 'info',
    })
    await get().refreshAll(active.schedule_date)
  },

  submitCompletionReport: async (sessionId, payload) => {
    const res = await apiRequest<SubmitReportResult>(`/reports/session/${sessionId}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    })
    saveCachedActiveSession(null)
    set({
      activeSession: null,
      isCompletionModalOpen: false,
      pendingNextTaskResult: res,
    })
    await get().refreshAll(res.session.schedule_date)
    return res
  },

  skipActivity: async (activityId, scheduleDate, reason) => {
    const userTz = useAuthStore.getState().user?.timezone
    const dt = scheduleDate || todayISOInTimezone(userTz)
    const params = new URLSearchParams({ schedule_date: dt })
    if (reason) params.set('reason', reason)
    await apiRequest(`/timetable/activities/${activityId}/skip?${params.toString()}`, {
      method: 'POST',
    })
    useUiStore.getState().pushToast({
      title: 'Activity skipped for today',
      description: 'Timetable recurring schedule remains unchanged.',
      variant: 'info',
    })
    await get().refreshAll(dt)
  },

  syncMasterExcel: async (force = false) => {
    const res = await apiRequest<MasterSyncResult>(`/timetable/sync?force=${force ? 'true' : 'false'}`, {
      method: 'POST',
    })
    await get().refreshAll()
    useUiStore.getState().pushToast({
      title: res.synced ? 'Master Excel synchronized' : 'Timetable already up to date',
      description: res.reason,
      variant: res.synced ? 'success' : 'info',
    })
    return res
  },

  setLeaveDay: async (leaveDate, leaveType, reason) => {
    await apiRequest('/leave', {
      method: 'PUT',
      body: JSON.stringify({ leave_date: leaveDate, leave_type: leaveType, reason: reason || null }),
    })
    await get().refreshAll(leaveDate)
    useUiStore.getState().pushToast({
      title: `Marked ${leaveDate} as ${leaveType}`,
      description: 'Scheduled tasks are marked leave-exempt and excluded from productive totals.',
      variant: 'info',
    })
  },

  removeLeaveDay: async (leaveDate) => {
    await apiRequest(`/leave/${leaveDate}`, { method: 'DELETE' })
    await get().refreshAll(leaveDate)
    useUiStore.getState().pushToast({
      title: `Removed leave/holiday for ${leaveDate}`,
      variant: 'info',
    })
  },

  rescheduleActivity: async ({ activityId, fromDate, toDate, newStartTime, newEndTime, reason }) => {
    await apiRequest(`/timetable/activities/${activityId}/reschedule`, {
      method: 'POST',
      body: JSON.stringify({
        from_date: fromDate,
        to_date: toDate,
        new_start_time: newStartTime || null,
        new_end_time: newEndTime || null,
        reason: reason || null,
      }),
    })
    await get().refreshAll(fromDate)
    useUiStore.getState().pushToast({
      title: `Activity rescheduled to ${toDate}`,
      variant: 'success',
    })
  },

  setManualActivityStatus: async ({ activityId, scheduleDate, status, reason }) => {
    await apiRequest(`/timetable/activities/${activityId}/status`, {
      method: 'POST',
      body: JSON.stringify({ schedule_date: scheduleDate, status, reason: reason || null }),
    })
    await get().refreshAll(scheduleDate)
    useUiStore.getState().pushToast({
      title: `Task status updated to ${status.replace('_', ' ')}`,
      variant: 'success',
    })
  },
}))
