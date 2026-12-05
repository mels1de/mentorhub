import type { TimeWindow, WeeklyWindow } from '@/api/availability'
import type { Problem } from '@/api/problem'

export const WEEKDAYS = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
] as const

export const MAX_WINDOWS_PER_DAY = 6

/** 00:00, 00:15 … 24:00: the API accepts quarter hours only. */
export const CLOCK_TIMES: readonly string[] = Array.from({ length: 97 }, (_, i) => {
  const minutes = i * 15
  return `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`
})

export function browserTimeZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone
}

/** IANA zones the browser knows, plus the saved one in case the browser lacks it. */
export function timeZones(current: string): string[] {
  const zones = new Set(Intl.supportedValuesOf('timeZone'))
  zones.add('UTC')
  zones.add(current)
  return [...zones].sort()
}

export function byWeekday(weekly: WeeklyWindow[]): TimeWindow[][] {
  const days: TimeWindow[][] = WEEKDAYS.map(() => [])
  for (const { weekday, start, end } of weekly) days[weekday]?.push({ start, end })
  return days
}

export function toWeekly(days: TimeWindow[][]): WeeklyWindow[] {
  return days.flatMap((windows, weekday) => windows.map((w) => ({ weekday, ...w })))
}

/** The window a new row starts with: right after the last one, an hour long. */
export function nextWindow(windows: TimeWindow[]): TimeWindow {
  const last = windows.at(-1)
  const start = last && last.end <= '23:00' ? last.end : '09:00'
  const end = CLOCK_TIMES[CLOCK_TIMES.indexOf(start) + 4] ?? '24:00'
  return { start, end }
}

/** One readable line from a 422: model-level messages come as "Value error, …". */
export function problemText(problem: Problem): string {
  const first = problem.errors[0]?.msg
  return first ? first.replace(/^Value error, /, '') : problem.detail
}

/** Today's date as YYYY-MM-DD in the given zone. */
export function todayIn(timeZone: string, now: Date = new Date()): string {
  // en-CA formats dates as YYYY-MM-DD.
  return new Intl.DateTimeFormat('en-CA', { timeZone }).format(now)
}
