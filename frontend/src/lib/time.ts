import type { TrackingSession } from '@/types'

/**
 * Compute accurate elapsed seconds from persisted server/offline timestamps,
 * never relying on a raw JS counter. Survives refresh, tab suspension, and phone lock.
 */
export function computeLiveElapsedSeconds(session: TrackingSession | null, nowMs = Date.now()): number {
  if (!session) return 0
  let total = session.accumulated_active_seconds || 0
  if (session.status === 'running' && session.last_resumed_at) {
    const resumedMs = new Date(session.last_resumed_at).getTime()
    if (!Number.isNaN(resumedMs)) {
      total += Math.max(0, Math.floor((nowMs - resumedMs) / 1000))
    }
  }
  return Math.max(0, total)
}

export function formatHMS(totalSeconds: number): string {
  const sec = Math.max(0, Math.floor(totalSeconds))
  const hours = Math.floor(sec / 3600)
  const mins = Math.floor((sec % 3600) / 60)
  const secs = sec % 60
  return [hours, mins, secs].map((v) => String(v).padStart(2, '0')).join(':')
}

export function formatMinutesHuman(minutes: number): string {
  if (minutes < 60) return `${Math.round(minutes)}m`
  const h = Math.floor(minutes / 60)
  const m = Math.round(minutes % 60)
  return m > 0 ? `${h}h ${m}m` : `${h}h`
}

export function formatSecondsHuman(seconds: number): string {
  return formatMinutesHuman(seconds / 60)
}

export function getGreeting(timezone?: string): string {
  try {
    const hourStr = new Intl.DateTimeFormat('en-US', {
      hour: 'numeric',
      hour12: false,
      timeZone: timezone || undefined,
    }).format(new Date())
    const hour = Number.parseInt(hourStr, 10)
    if (hour < 12) return 'Good morning'
    if (hour < 17) return 'Good afternoon'
    return 'Good evening'
  } catch {
    const h = new Date().getHours()
    if (h < 12) return 'Good morning'
    if (h < 17) return 'Good afternoon'
    return 'Good evening'
  }
}

export function formatClockInTimezone(date: Date, timezone?: string): string {
  try {
    return new Intl.DateTimeFormat('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
      timeZone: timezone || undefined,
    }).format(date)
  } catch {
    return date.toLocaleTimeString()
  }
}

export function formatDateInTimezone(date: Date, timezone?: string): string {
  try {
    return new Intl.DateTimeFormat('en-US', {
      weekday: 'long',
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      timeZone: timezone || undefined,
    }).format(date)
  } catch {
    return date.toDateString()
  }
}

export function todayISOInTimezone(timezone?: string): string {
  try {
    const parts = new Intl.DateTimeFormat('en-CA', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      timeZone: timezone || undefined,
    }).formatToParts(new Date())
    const get = (type: string) => parts.find((p) => p.type === type)?.value || ''
    return `${get('year')}-${get('month')}-${get('day')}`
  } catch {
    return new Date().toISOString().slice(0, 10)
  }
}

export function formatTimestampLocal(iso: string | null | undefined, timezone?: string): string {
  if (!iso) return '—'
  try {
    return new Intl.DateTimeFormat('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      timeZone: timezone || undefined,
    }).format(new Date(iso))
  } catch {
    return iso
  }
}
