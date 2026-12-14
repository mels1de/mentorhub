import type { SessionStats } from '@/api/dashboard'

const STATUS_LABELS = {
  completed: 'Completed',
  confirmed: 'Confirmed',
  pending: 'Waiting',
  cancelled: 'Cancelled',
  expired: 'Expired',
} as const

export function statusBars(stats: SessionStats): { label: string; value: number }[] {
  return Object.entries(STATUS_LABELS).map(([status, label]) => ({
    label,
    value: stats.by_status[status as keyof typeof STATUS_LABELS] ?? 0,
  }))
}

/** 90 -> "1.5", 120 -> "2" */
export const hours = (minutes: number): string => String(Math.round(minutes / 6) / 10)

export const dollars = (amount: string): string =>
  `$${Number(amount).toLocaleString('en-US', { maximumFractionDigits: 0 })}`
