import type { FreeWindow } from '@/api/bookings'

export const DURATIONS = [30, 60, 90, 120] as const
export type Duration = (typeof DURATIONS)[number]

const MINUTE = 60_000
const QUARTER = 15 * MINUTE

/** Bookable start times: every `step` minutes inside each free window, on quarter hours. */
export function startTimes(windows: FreeWindow[], minutes: Duration, step = 30): Date[] {
  const starts: Date[] = []
  for (const window of windows) {
    const end = Date.parse(window.end)
    let t = Math.ceil(Date.parse(window.start) / QUARTER) * QUARTER
    while (t + minutes * MINUTE <= end) {
      starts.push(new Date(t))
      t += step * MINUTE
    }
  }
  return starts
}

/** Start times grouped by the viewer's local date, in order. */
export function byLocalDay(starts: Date[], timeZone?: string): Map<string, Date[]> {
  const key = new Intl.DateTimeFormat('en-CA', { timeZone })
  const days = new Map<string, Date[]>()
  for (const start of starts) {
    const day = key.format(start)
    days.set(day, [...(days.get(day) ?? []), start])
  }
  return days
}

/** Midnight at the start of the viewer's local day, `weeks` weeks from today. */
export function weekStart(weeks: number, now: Date = new Date()): Date {
  const start = new Date(now)
  start.setHours(0, 0, 0, 0)
  start.setDate(start.getDate() + weeks * 7)
  return start
}

export function addDays(date: Date, days: number): Date {
  const next = new Date(date)
  next.setDate(next.getDate() + days)
  return next
}

export function estimate(hourlyRate: string, minutes: number): string {
  return ((Number(hourlyRate) * minutes) / 60).toFixed(2)
}
