import type { PlanSummary } from '@/api/ai'

export const PLAN_WEEKS = 8
/** The notification may be missed (no WebSocket), so an unfinished plan is also asked for. */
export const POLL_MS = 3000

export const LEVELS = [
  { value: 'beginner', label: 'Beginner' },
  { value: 'intermediate', label: 'Some experience' },
  { value: 'advanced', label: 'Experienced' },
] as const

export const plansKey = (userId: string | undefined) => ['plans', userId] as const

export const progress = (plan: PlanSummary): number =>
  Math.round((plan.done_weeks.length / PLAN_WEEKS) * 100)

export const levelLabel = (level: PlanSummary['level']): string =>
  LEVELS.find((l) => l.value === level)?.label ?? level
