import { describe, expect, it } from 'vitest'
import { computeLiveElapsedSeconds, formatHMS, formatMinutesHuman } from './time'
import type { TrackingSession } from '@/types'

describe('timestamp stopwatch helpers', () => {
  it('computes elapsed seconds from accumulated + running delta', () => {
    const t0 = new Date('2026-12-13T10:00:00Z').getTime()
    const now = t0 + 125_000 // +125s
    const session: TrackingSession = {
      id: 1,
      activity_id: 1,
      schedule_date: '2026-12-13',
      activity_title: 'Test',
      category_id: 1,
      category_name: 'Project',
      category_color: '#3b82f6',
      planned_start_time: '10:00',
      planned_end_time: '11:00',
      planned_duration_minutes: 60,
      is_unscheduled: false,
      is_break: false,
      started_at: '2026-12-13T09:50:00Z',
      last_resumed_at: '2026-12-13T10:00:00Z',
      ended_at: null,
      status: 'running',
      accumulated_active_seconds: 300,
      total_paused_seconds: 60,
      pause_count: 1,
      current_elapsed_seconds: 425,
      server_now: '2026-12-13T10:02:05Z',
      events: [],
      completion_report: null,
    }
    expect(computeLiveElapsedSeconds(session, now)).toBe(425)
    expect(formatHMS(425)).toBe('00:07:05')
  })

  it('freezes elapsed seconds when paused', () => {
    const session = {
      status: 'paused',
      accumulated_active_seconds: 900,
      last_resumed_at: null,
    } as TrackingSession
    expect(computeLiveElapsedSeconds(session, Date.now() + 999_999)).toBe(900)
    expect(formatMinutesHuman(90)).toBe('1h 30m')
  })
})
