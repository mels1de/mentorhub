import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { AxiosError, type AxiosResponse } from 'axios'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as bookingsApi from '@/api/bookings'
import type { Mentor } from '@/api/mentors'
import { useAuthStore } from '@/stores/auth'

import BookingPanel from '../BookingPanel.vue'

vi.mock('@/api/bookings')
const api = vi.mocked(bookingsApi)

const mentor: Mentor = {
  id: 'm1',
  display_name: 'Olena',
  headline: 'Python',
  bio: 'Bio',
  hourly_rate: '40.00',
  years_of_experience: 5,
  rating_avg: null,
  reviews_count: 0,
  skills: [],
  created_at: '2026-12-01T10:00:00Z',
  avatar_url: null,
}

// Two hours tomorrow: 60-minute sessions can start at +0, +30 and +60 minutes.
const start = new Date(Date.now() + 86_400_000)
start.setMinutes(0, 0, 0)
const windowEnd = new Date(start.getTime() + 2 * 3_600_000)

async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 20))
  await flushPromises()
}

async function mountPanel(role: 'mentee' | 'mentor' | null) {
  setActivePinia(createPinia())
  const auth = useAuthStore()
  if (role) {
    auth.user = {
      id: 'u1',
      email: 'a@example.com',
      role,
      is_active: true,
      is_email_verified: true,
      is_2fa_enabled: false,
      created_at: '2026-12-01T10:00:00Z',
    }
    auth.accessToken = 'token'
  }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/mentors/:id', name: 'mentor', component: { template: '<div />' } },
      { path: '/login', name: 'login', component: { template: '<div />' } },
      { path: '/bookings', name: 'bookings', component: { template: '<div />' } },
    ],
  })
  await router.push('/mentors/m1')
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(BookingPanel, {
    props: { mentor },
    global: { plugins: [router, [VueQueryPlugin, { queryClient }]] },
  })
  await settle()
  return wrapper
}

describe('BookingPanel', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    api.fetchFreeTime.mockResolvedValue({
      timezone: 'Europe/Warsaw',
      windows: [{ start: start.toISOString(), end: windowEnd.toISOString() }],
    })
  })

  it('offers start times that fit the chosen length', async () => {
    const wrapper = await mountPanel('mentee')

    expect(wrapper.findAll('[data-testid=slot]')).toHaveLength(3)
    await wrapper
      .findAll('button')
      .find((b) => b.text() === '120 min')!
      .trigger('click')
    expect(wrapper.findAll('[data-testid=slot]')).toHaveLength(1)
  })

  it('books the chosen time with a note', async () => {
    api.createBooking.mockResolvedValue({} as bookingsApi.Booking)
    const wrapper = await mountPanel('mentee')

    await wrapper.findAll('[data-testid=slot]')[1]!.trigger('click')
    expect(wrapper.get('[data-testid=confirm]').text()).toContain('$40.00')
    await wrapper.get('textarea').setValue('  Code review  ')
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Request booking')!
      .trigger('click')
    await settle()

    expect(api.createBooking).toHaveBeenCalledWith({
      mentor_id: 'm1',
      start: new Date(start.getTime() + 30 * 60_000).toISOString(),
      duration_minutes: 60,
      note: 'Code review',
    })
    expect(wrapper.text()).toContain('Request sent.')
  })

  it('explains a slot taken by someone else', async () => {
    const response = {
      status: 409,
      data: { code: 'slot_taken', detail: 'x' },
      headers: {},
    } as AxiosResponse
    api.createBooking.mockRejectedValue(
      new AxiosError('fail', '409', undefined, undefined, response),
    )
    const wrapper = await mountPanel('mentee')

    await wrapper.findAll('[data-testid=slot]')[0]!.trigger('click')
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Request booking')!
      .trigger('click')
    await settle()

    expect(wrapper.text()).toContain('Someone has just booked this time.')
  })

  it('asks guests to log in and tells mentors they cannot book', async () => {
    const guest = await mountPanel(null)
    await guest.findAll('[data-testid=slot]')[0]!.trigger('click')
    expect(guest.get('[data-testid=confirm] a').attributes('href')).toContain('/login?redirect=')

    const asMentor = await mountPanel('mentor')
    await asMentor.findAll('[data-testid=slot]')[0]!.trigger('click')
    expect(asMentor.text()).toContain('Only mentee accounts can book sessions.')
  })
})
