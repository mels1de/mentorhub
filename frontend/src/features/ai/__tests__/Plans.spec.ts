import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/api/ai'

import { POLL_MS } from '../plans'
import PlansView from '../PlansView.vue'
import PlanView from '../PlanView.vue'

vi.mock('@/api/ai')
const mocked = vi.mocked(api)

const plan = (extra: Partial<api.Plan> = {}): api.Plan => ({
  id: 'p1',
  goal: 'I want my first backend job',
  level: 'beginner',
  hours_per_week: 6,
  status: 'ready',
  done_weeks: [1, 2],
  created_at: '2026-12-14T10:00:00Z',
  weeks: Array.from({ length: 8 }, (_, n) => ({
    topic: `Topic ${n + 1}`,
    tasks: ['Read', 'Write'],
    result: 'Something to show',
  })),
  ...extra,
})

async function open(path: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/plans', name: 'plans', component: PlansView },
      { path: '/plans/:id', name: 'plan', component: PlanView, props: true },
      { path: '/match', name: 'ai-match', component: { template: '<div />' } },
    ],
  })
  await router.push(path)
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(
    { template: '<RouterView />' },
    { global: { plugins: [router, createPinia(), [VueQueryPlugin, { queryClient }]] } },
  )
  await flushPromises()
  return { wrapper, router }
}

describe('learning plans', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    mocked.fetchPlans.mockResolvedValue({ items: [], next_cursor: null, has_more: false })
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  it('checks the form, asks for a plan and opens it', async () => {
    const { wrapper, router } = await open('/plans')
    await wrapper.get('textarea').setValue('Vue')
    await wrapper.get('input').setValue('100')
    await wrapper.get('form').trigger('submit')
    expect(wrapper.text()).toContain('at least 10 characters')
    expect(wrapper.text()).toContain('from 1 to 40')
    expect(mocked.requestPlan).not.toHaveBeenCalled()

    mocked.requestPlan.mockResolvedValue(plan({ status: 'pending' }))
    mocked.fetchPlan.mockResolvedValue(plan({ status: 'pending', weeks: null }))
    await wrapper.get('textarea').setValue(' I want my first backend job ')
    await wrapper.get('input').setValue('6')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(mocked.requestPlan.mock.calls[0]![0]).toEqual({
      goal: 'I want my first backend job',
      level: 'beginner',
      hours_per_week: 6,
    })
    expect(router.currentRoute.value.path).toBe('/plans/p1')
    expect(wrapper.text()).toContain('Writing your plan')
  })

  it('shows the weeks as soon as the plan is ready', async () => {
    vi.useFakeTimers()
    mocked.fetchPlan.mockResolvedValueOnce(plan({ status: 'pending', weeks: null }))
    const { wrapper } = await open('/plans/p1')
    expect(wrapper.findAll('[data-testid=week]')).toHaveLength(0)

    mocked.fetchPlan.mockResolvedValue(plan())
    await vi.advanceTimersByTimeAsync(POLL_MS + 10)
    await flushPromises()

    expect(wrapper.findAll('[data-testid=week]')).toHaveLength(8)
    expect(wrapper.text()).toContain('2 of 8 weeks done')
    await vi.advanceTimersByTimeAsync(POLL_MS * 3)
    expect(mocked.fetchPlan).toHaveBeenCalledTimes(2)
  })

  it('ticks a week off', async () => {
    mocked.fetchPlan.mockResolvedValue(plan())
    mocked.updateWeek.mockResolvedValue(plan({ done_weeks: [1, 2, 3] }))
    const { wrapper } = await open('/plans/p1')

    await wrapper.findAll('input[type=checkbox]')[2]!.setValue(true)
    await flushPromises()

    expect(mocked.updateWeek).toHaveBeenCalledWith('p1', 3, true)
    expect(wrapper.text()).toContain('3 of 8 weeks done')
  })

  it('asks before it deletes', async () => {
    mocked.fetchPlan.mockResolvedValue(plan())
    mocked.deletePlan.mockResolvedValue()
    const { wrapper, router } = await open('/plans/p1')
    const button = wrapper.findAll('button').at(-1)!

    await button.trigger('click')
    expect(mocked.deletePlan).not.toHaveBeenCalled()
    await button.trigger('click')
    await flushPromises()

    expect(mocked.deletePlan).toHaveBeenCalledWith('p1')
    expect(router.currentRoute.value.name).toBe('plans')
  })
})
