import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/moderation'

import AdminReviewsView from '../AdminReviewsView.vue'

vi.mock('@/api/moderation')
const mocked = vi.mocked(api)

const review: api.ModeratedReview = {
  id: 'r1',
  mentor_id: 'm1',
  rating: 1,
  comment: 'What an idiot',
  moderation: 'flagged',
  moderation_reason: 'insult',
  created_at: '2026-12-14T10:00:00Z',
}
const pageOf = (items: api.ModeratedReview[]): api.ModeratedReviewPage => ({
  items,
  total: items.length,
  page: 1,
  size: 20,
  pages: items.length ? 1 : 0,
})

async function open() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(AdminReviewsView, {
    global: {
      plugins: [[VueQueryPlugin, { queryClient }]],
      stubs: { RouterLink: RouterLinkStub },
    },
  })
  await flushPromises()
  return wrapper
}

describe('AdminReviewsView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
  })

  it('shows what waits for a decision and removes it once decided', async () => {
    mocked.fetchModeration.mockResolvedValueOnce(pageOf([review]))
    mocked.fetchModeration.mockResolvedValue(pageOf([]))
    mocked.decideReview.mockResolvedValue({ ...review, moderation: 'approved' })
    const wrapper = await open()
    expect(mocked.fetchModeration).toHaveBeenCalledWith('flagged', 1)
    expect(wrapper.get('[data-testid=review]').text()).toContain('Insult')

    const show = wrapper.findAll('button').find((b) => b.text() === 'Show comment')!
    await show.trigger('click')
    await flushPromises()

    expect(mocked.decideReview).toHaveBeenCalledWith('r1', 'approved')
    expect(wrapper.get('[data-testid=empty]').text()).toContain('Nothing is waiting')
  })

  it('shows an error', async () => {
    mocked.fetchModeration.mockRejectedValue(new Error('offline'))
    expect((await open()).find('[role=alert]').exists()).toBe(true)
  })
})
