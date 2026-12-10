import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as mentorsApi from '@/api/mentors'
import * as skillsApi from '@/api/skills'

import CatalogView from '../CatalogView.vue'

vi.mock('@/api/mentors')
vi.mock('@/api/skills')
const mentors = vi.mocked(mentorsApi)
const skills = vi.mocked(skillsApi)

const python: skillsApi.Skill = {
  id: 's1',
  name: 'Python',
  slug: 'python',
  category: 'language',
  is_active: true,
  created_at: '2026-12-01T10:00:00Z',
}

function card(n: number): mentorsApi.MentorCard {
  return {
    id: `m${n}`,
    display_name: `Mentor ${n}`,
    headline: 'Python engineer',
    hourly_rate: '45.00',
    years_of_experience: 5,
    rating_avg: n === 1 ? '4.67' : null,
    reviews_count: n === 1 ? 3 : 0,
    skills: [python],
    created_at: '2026-12-01T10:00:00Z',
    avatar_url: null,
  }
}

function page(items: mentorsApi.MentorCard[], extra: Partial<mentorsApi.MentorPage> = {}) {
  return { items, total: items.length, page: 1, size: 12, pages: 1, ...extra }
}

async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 20))
  await flushPromises()
}

async function mountAt(url: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/mentors', name: 'catalog', component: CatalogView },
      { path: '/mentors/:id', name: 'mentor', component: { template: '<div />' } },
    ],
  })
  await router.push(url)
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(CatalogView, {
    global: { plugins: [router, [VueQueryPlugin, { queryClient }]] },
  })
  await settle()
  return { wrapper, router }
}

describe('CatalogView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    skills.fetchAllSkills.mockResolvedValue([python])
    mentors.searchMentors.mockResolvedValue(page([card(1), card(2)]))
  })

  it('shows mentors for the filters in the URL', async () => {
    const { wrapper } = await mountAt('/mentors?skill=s1&min_rating=4')

    expect(mentors.searchMentors.mock.calls[0]![0]).toEqual({
      page: 1,
      size: 12,
      skill_ids: ['s1'],
      skills_mode: 'any',
      min_rating: '4',
    })
    expect(wrapper.findAll('[data-testid=mentor-card]')).toHaveLength(2)
    expect(wrapper.get('[data-testid=total]').text()).toBe('2 mentors')
    expect(wrapper.findAll('[data-testid=rating]').map((r) => r.text())).toEqual([
      '★4.7(3 reviews)',
      'New mentor',
    ])
    expect(
      (wrapper.get('[data-testid=skill-options] input').element as HTMLInputElement).checked,
    ).toBe(true)
  })

  it('puts the search text into the URL after a short pause', async () => {
    const { wrapper, router } = await mountAt('/mentors?page=3')

    await wrapper.get('input[type=search][aria-label="Search mentors"]').setValue('olna')
    await new Promise((resolve) => setTimeout(resolve, 350))
    await settle()

    expect(router.currentRoute.value.query).toEqual({ q: 'olna' })
    expect(mentors.searchMentors).toHaveBeenLastCalledWith(
      expect.objectContaining({ q: 'olna', page: 1 }),
      expect.anything(),
    )
  })

  it('pages through results', async () => {
    mentors.searchMentors.mockResolvedValue(page([card(1)], { total: 30, pages: 3 }))
    const { wrapper, router } = await mountAt('/mentors')

    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Next')!
      .trigger('click')
    await settle()

    expect(router.currentRoute.value.query).toEqual({ page: '2' })
  })

  it('says so when nothing matches', async () => {
    mentors.searchMentors.mockResolvedValue(page([]))
    const { wrapper } = await mountAt('/mentors?max_price=1')

    expect(wrapper.find('[data-testid=empty]').exists()).toBe(true)
  })
})
