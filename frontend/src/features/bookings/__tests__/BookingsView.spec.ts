import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/api/bookings'
import { useAuthStore } from '@/stores/auth'

import BookingsView from '../BookingsView.vue'

vi.mock('@/api/bookings')
vi.mock('@/api/notes', () => ({
  fetchNotes: vi.fn<() => Promise<null>>().mockResolvedValue(null),
}))
const bookings = vi.mocked(api)

const HOUR = 3_600_000

function booking(id: string, status: api.Booking['status'], startsIn: number): api.Booking {
  const start = new Date(Date.now() + startsIn * HOUR)
  return {
    id,
    mentor: { id: 'm1', display_name: 'Olena Kovalenko' },
    mentee_id: 'u1',
    start: start.toISOString(),
    end: new Date(start.getTime() + HOUR).toISOString(),
    duration_minutes: 60,
    status,
    price: '45.00',
    note: 'Code review',
    cancelled_by: null,
    cancel_reason: null,
    created_at: '2026-12-01T10:00:00Z',
  }
}

async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 20))
  await flushPromises()
}

async function mountAs(role: 'mentee' | 'mentor', url = '/bookings') {
  setActivePinia(createPinia())
  useAuthStore().user = {
    id: 'u1',
    email: 'a@example.com',
    role,
    is_active: true,
    is_email_verified: true,
    is_2fa_enabled: false,
    created_at: '2026-12-01T10:00:00Z',
  }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/bookings', name: 'bookings', component: BookingsView },
      { path: '/mentors', name: 'catalog', component: { template: '<div />' } },
      { path: '/mentors/:id', name: 'mentor', component: { template: '<div />' } },
    ],
  })
  await router.push(url)
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(BookingsView, {
    global: { plugins: [router, [VueQueryPlugin, { queryClient }]] },
  })
  await settle()
  const button = (text: string) => wrapper.findAll('button').find((b) => b.text() === text)!
  return { wrapper, router, button }
}

describe('BookingsView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
  })

  it('lets the mentor confirm a request', async () => {
    bookings.listBookings.mockResolvedValue({
      items: [booking('b1', 'pending', 48)],
      next_cursor: null,
      has_more: false,
    })
    bookings.actOnBooking.mockResolvedValue(booking('b1', 'confirmed', 48))
    const { wrapper, button } = await mountAs('mentor')

    expect(wrapper.get('[data-testid=status]').text()).toBe('pending')
    await button('Confirm').trigger('click')
    await settle()

    expect(bookings.actOnBooking).toHaveBeenCalledWith('b1', 'confirm', '')
    expect(bookings.listBookings).toHaveBeenCalledTimes(2)
  })

  it('asks the mentee for an optional reason before cancelling', async () => {
    bookings.listBookings.mockResolvedValue({
      items: [booking('b1', 'confirmed', 48)],
      next_cursor: null,
      has_more: false,
    })
    bookings.actOnBooking.mockResolvedValue(booking('b1', 'cancelled', 48))
    const { wrapper, button } = await mountAs('mentee')

    await button('Cancel').trigger('click')
    expect(bookings.actOnBooking).not.toHaveBeenCalled()
    await wrapper.get('input').setValue('Sick')
    await button('Cancel booking').trigger('click')
    await settle()

    expect(bookings.actOnBooking).toHaveBeenCalledWith('b1', 'cancel', 'Sick')
  })

  it('lets the mentee review a completed session', async () => {
    bookings.listBookings.mockResolvedValue({
      items: [booking('b1', 'completed', -48)],
      next_cursor: null,
      has_more: false,
    })
    bookings.fetchBookingReview.mockResolvedValue(null)
    bookings.createReview.mockResolvedValue({
      id: 'r1',
      rating: 4,
      comment: 'Helpful',
      comment_hidden: false,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    })
    const { wrapper, button } = await mountAs('mentee', '/bookings?period=past')

    expect(bookings.listBookings).toHaveBeenCalledWith({ period: 'past', limit: 10 })
    await wrapper.get('[aria-label="4 out of 5"]').trigger('click')
    await wrapper.get('[data-testid=review-box] textarea').setValue('Helpful')
    expect(button('Leave a review').attributes('type')).toBe('submit')
    await wrapper.get('[data-testid=review-box] form').trigger('submit')
    await settle()

    expect(bookings.createReview).toHaveBeenCalledWith('b1', { rating: 4, comment: 'Helpful' })
  })

  it('points a mentee without sessions to the catalog', async () => {
    bookings.listBookings.mockResolvedValue({ items: [], next_cursor: null, has_more: false })
    const { wrapper } = await mountAs('mentee')

    expect(wrapper.get('[data-testid=empty] a').attributes('href')).toBe('/mentors')
  })
})
