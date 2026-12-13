import type { TrackingSession } from '@/types'

export interface QueuedSessionEvent {
  action: 'start' | 'pause' | 'resume' | 'stop' | 'discard'
  client_session_uuid: string
  timestamp: string
  activity_id?: number | null
  schedule_date?: string
  activity_title?: string
  category_id?: number | null
  is_break?: boolean
  notes?: string
}

const QUEUE_KEY = 'pos_offline_session_queue_v1'
const ACTIVE_CACHE_KEY = 'pos_cached_active_session_v1'
const REPORT_DRAFT_PREFIX = 'pos_report_draft_'

export function getOfflineQueue(): QueuedSessionEvent[] {
  try {
    const raw = localStorage.getItem(QUEUE_KEY)
    return raw ? JSON.parse(raw) : []
  } catch {
    return []
  }
}

export function enqueueOfflineEvent(ev: QueuedSessionEvent): void {
  const queue = getOfflineQueue()
  queue.push(ev)
  localStorage.setItem(QUEUE_KEY, JSON.stringify(queue))
}

export function clearOfflineQueue(): void {
  localStorage.removeItem(QUEUE_KEY)
}

export function saveCachedActiveSession(session: TrackingSession | null): void {
  if (!session) {
    localStorage.removeItem(ACTIVE_CACHE_KEY)
  } else {
    localStorage.setItem(ACTIVE_CACHE_KEY, JSON.stringify(session))
  }
}

export function getCachedActiveSession(): TrackingSession | null {
  try {
    const raw = localStorage.getItem(ACTIVE_CACHE_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export function saveReportDraft(sessionId: number, draft: Record<string, unknown>): void {
  try {
    localStorage.setItem(`${REPORT_DRAFT_PREFIX}${sessionId}`, JSON.stringify(draft))
  } catch {
    // ignore storage quota errors
  }
}

export function loadReportDraft(sessionId: number): Record<string, unknown> | null {
  try {
    const raw = localStorage.getItem(`${REPORT_DRAFT_PREFIX}${sessionId}`)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export function clearReportDraft(sessionId: number): void {
  localStorage.removeItem(`${REPORT_DRAFT_PREFIX}${sessionId}`)
}
