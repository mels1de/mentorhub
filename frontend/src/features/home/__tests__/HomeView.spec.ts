import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { AxiosError, AxiosHeaders } from 'axios'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { User, UserRole } from '@/api/auth'
import * as bookings from '@/api/bookings'
import * as dashboard from '@/api/dashboard'
import * as mentors from '@/api/mentors'
import { useAuthStore } from '@/stores/auth'

import HomeView from '../HomeView.vue'

vi.mock('@/api/bookings')
vi.mock('@/api/dashboard')
vi.mock('@/api/mentors')
const api = vi.mocked(dashboard)

const sessions: dashboard.SessionStats = {
  by_status: { pending: 2, confirmed: 1, completed: 5, cancelled: 1, expired: 0 },
  upcoming: 1,
  minutes: 330,
  amount: '1250.00',
  people: 3,
  weeks: [{ start: '2026-12-07', sessions: 5, amount: '1250.00' }],
}
const PAGES = [
  'catalog',
  'bookings',
  'ai-match',
  'account',
  'mentor',
  'mentor-profile',
  'admin-users',
  'admin-leads',
  'get-matched',
  'register',
]

async function open(role?: UserRole) {
  const stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: stub },
      ...PAGES.map((name) => ({ path: `/${name}/:id?`, name, component: stub })),
    ],
  })
  await router.push('/')
  const pinia = createPinia()
  setActivePinia(pinia)
  if (role) {
    const user = { id: 'u1', email: 'a@example.com', role, is_email_verified: true }
    useAuthStore().user = user as User
  }
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(HomeView, {
    global: { plugins: [router, pinia, [VueQueryPlugin, { queryClient }]] },
  })
  await vi.dynamicImportSettled()
  await flushPromises()
  return { wrapper, router }
}

describe('HomeView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(bookings.listBookings).mockResolvedValue({
      items: [],
      next_cursor: null,
      has_more: false,
    })
  })

  it('shows a guest the landing page with real numbers and a search', async () => {
    api.fetchPlatformStats.mockResolvedValue({
      mentors: 29,
      sessions: 116,
      reviews: 80,
      rating_avg: '4.32',
      top_skills: [{ id: 's1', name: 'Python', mentors: 9 }],
    })
    vi.mocked(mentors.searchMentors).mockRejectedValue(new Error('down'))
    const { wrapper, router } = await open()

    expect(wrapper.get('[data-testid=numbers]').text()).toContain('116')
    expect(wrapper.get('[data-testid=top-skills] a').attributes('href')).toBe('/catalog?skill=s1')
    expect(wrapper.find('[data-testid=top-mentors]').exists()).toBe(false)

    await wrapper.get('input[type=search]').setValue(' vue ')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/catalog?q=vue')
  })

  it('shows a mentee their numbers', async () => {
    api.fetchMenteeDashboard.mockResolvedValue(sessions)
    const { wrapper } = await open('mentee')
    const tiles = wrapper.findAll('[data-testid=stat]').map((t) => t.text())

    expect(tiles[1]).toContain('5')
    expect(tiles[1]).toContain('$1,250')
    expect(tiles[2]).toContain('5.5')
    expect(wrapper.find('[data-testid=no-sessions]').exists()).toBe(true)
  })

  it('sends a mentor without a profile to create one', async () => {
    const config = { headers: new AxiosHeaders() }
    const data = { title: 'Not Found', status: 404, code: 'mentor_not_found', detail: 'None.' }
    const response = { status: 404, data, statusText: '', headers: {}, config }
    api.fetchMentorDashboard.mockRejectedValue(new AxiosError('x', 'ERR', config, null, response))
    const { wrapper } = await open('mentor')

    expect(wrapper.text()).toContain('Create your mentor profile')
  })

  it('shows an admin the whole platform', async () => {
    api.fetchAdminDashboard.mockResolvedValue({
      users: { mentee: 20, mentor: 10, admin: 1 },
      published_mentors: 9,
      leads_30_days: 4,
      sessions,
      top_skills: [{ id: 's1', name: 'Python', mentors: 9 }],
    })
    const { wrapper } = await open('admin')

    expect(wrapper.find('[data-testid=stat]').text()).toContain('31')
    expect(wrapper.findAll('[data-testid=bar]').at(-1)!.text()).toContain('Python')
  })

  it('reports a failure instead of showing zeros', async () => {
    api.fetchMenteeDashboard.mockRejectedValue(new Error('down'))
    const { wrapper } = await open('mentee')

    expect(wrapper.find('[role=alert]').exists()).toBe(true)
    expect(wrapper.find('[data-testid=stat]').exists()).toBe(false)
  })
})
