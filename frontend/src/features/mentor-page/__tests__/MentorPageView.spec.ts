import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { AxiosError, type AxiosResponse } from 'axios'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as bookingsApi from '@/api/bookings'
import * as mentorsApi from '@/api/mentors'

import MentorPageView from '../MentorPageView.vue'

vi.mock('@/api/mentors')
vi.mock('@/api/bookings')
const mentors = vi.mocked(mentorsApi)

const olena: mentorsApi.Mentor = {
  id: 'm1',
  display_name: 'Olena Kovalenko',
  headline: 'Senior Python engineer',
  bio: 'Line one.\nLine two.',
  hourly_rate: '45.50',
  years_of_experience: 8,
  rating_avg: '4.50',
  reviews_count: 2,
  skills: [],
  created_at: '2026-12-01T10:00:00Z',
  avatar_url: 'https://s3.test/a.png',
}

function review(id: string, rating: number): mentorsApi.Review {
  return {
    id,
    rating,
    comment: `Comment ${id}`,
    comment_hidden: false,
    created_at: '2026-12-05T10:00:00Z',
    updated_at: '2026-12-05T10:00:00Z',
  }
}

async function mountPage() {
  setActivePinia(createPinia())
  vi.mocked(bookingsApi).fetchFreeTime.mockResolvedValue({ timezone: 'UTC', windows: [] })
  const stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/mentors', name: 'catalog', component: stub },
      { path: '/login', name: 'login', component: stub },
      { path: '/bookings', name: 'bookings', component: stub },
    ],
  })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(MentorPageView, {
    props: { id: 'm1' },
    global: { plugins: [router, [VueQueryPlugin, { queryClient }]] },
  })
  await new Promise((resolve) => setTimeout(resolve, 20))
  await flushPromises()
  return wrapper
}

describe('MentorPageView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    mentors.fetchMentor.mockResolvedValue(olena)
  })

  it('shows the profile and loads more reviews on demand', async () => {
    mentors.fetchReviews
      .mockResolvedValueOnce({ items: [review('r1', 5)], next_cursor: 'c1', has_more: true })
      .mockResolvedValueOnce({ items: [review('r2', 4)], next_cursor: null, has_more: false })
    const wrapper = await mountPage()

    expect(wrapper.get('h1').text()).toBe('Olena Kovalenko')
    expect(wrapper.get('img').attributes('src')).toBe('https://s3.test/a.png')
    expect(wrapper.get('[data-testid=bio]').text()).toContain('Line two.')
    expect(wrapper.findAll('[data-testid=review]')).toHaveLength(1)
    expect(wrapper.find('[data-testid=booking-panel]').exists()).toBe(true)

    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Show more reviews')!
      .trigger('click')
    await flushPromises()

    expect(mentors.fetchReviews).toHaveBeenLastCalledWith('m1', 'c1')
    expect(wrapper.findAll('[data-testid=review]')).toHaveLength(2)
  })

  it('explains a hidden or unknown mentor', async () => {
    const response = {
      status: 404,
      data: { code: 'mentor_not_found' },
      headers: {},
    } as AxiosResponse
    mentors.fetchMentor.mockRejectedValue(
      new AxiosError('fail', '404', undefined, undefined, response),
    )
    mentors.fetchReviews.mockResolvedValue({ items: [], next_cursor: null, has_more: false })

    const wrapper = await mountPage()

    expect(wrapper.find('[data-testid=not-found]').exists()).toBe(true)
  })
})
