import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { AxiosError, type AxiosResponse } from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/skills'

import AdminSkillsView from '../AdminSkillsView.vue'

vi.mock('@/api/skills')
const mocked = vi.mocked(api)

const python: api.Skill = {
  id: '1',
  name: 'Python',
  slug: 'python',
  category: 'language',
  is_active: true,
  created_at: '2026-11-29T10:00:00Z',
}

function pageOf(items: api.Skill[], extra: Partial<api.SkillPage> = {}): api.SkillPage {
  return { items, total: items.length, page: 1, size: 20, pages: 1, ...extra }
}

function problem(status: number, body: object): AxiosError {
  const response = { status, data: body, headers: {} } as AxiosResponse
  return new AxiosError('fail', String(status), undefined, undefined, response)
}

async function settle(ms = 20): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, ms))
  await flushPromises()
}

async function mountView() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(AdminSkillsView, {
    global: { plugins: [[VueQueryPlugin, { queryClient }]] },
  })
  await settle()
  const button = (text: string) => wrapper.findAll('button').find((b) => b.text() === text)!
  return { wrapper, button }
}

describe('AdminSkillsView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    mocked.fetchSkills.mockResolvedValue(pageOf([python]))
  })

  it('lists skills', async () => {
    const { wrapper } = await mountView()

    expect(wrapper.get('[data-testid=skill-row]').text()).toContain('Python')
  })

  it('shows the empty state', async () => {
    mocked.fetchSkills.mockResolvedValue(pageOf([], { pages: 0 }))
    const { wrapper } = await mountView()

    expect(wrapper.text()).toContain('No skills found.')
  })

  it('shows the error state', async () => {
    mocked.fetchSkills.mockRejectedValue(problem(500, {}))
    const { wrapper } = await mountView()

    expect(wrapper.get('[role=alert]').text()).toContain('Something went wrong')
  })

  it('creates a skill, closes the form and reloads the list', async () => {
    mocked.createSkill.mockResolvedValue({ ...python, name: 'Go' })
    const { wrapper, button } = await mountView()

    await button('Add skill').trigger('click')
    await wrapper.get('form input').setValue('Go')
    await wrapper.get('form').trigger('submit')
    await settle()

    expect(mocked.createSkill.mock.calls[0]![0]).toEqual({ name: 'Go', category: 'language' })
    expect(wrapper.find('form').exists()).toBe(false)
    expect(mocked.fetchSkills).toHaveBeenCalledTimes(2)
  })

  it('validates the name before calling the API', async () => {
    const { wrapper, button } = await mountView()

    await button('Add skill').trigger('click')
    await wrapper.get('form input').setValue('Пайтон')
    await wrapper.get('form').trigger('submit')
    await settle()

    expect(wrapper.get('form').text()).toContain('Use Latin letters')
    expect(mocked.createSkill).not.toHaveBeenCalled()
  })

  it('shows a name conflict under the field and keeps the form open', async () => {
    mocked.updateSkill.mockRejectedValue(
      problem(409, { code: 'skill_exists', detail: 'This name is already used.' }),
    )
    const { wrapper, button } = await mountView()

    await button('Edit').trigger('click')
    await wrapper.get('form input').setValue('Vue')
    await wrapper.get('form').trigger('submit')
    await settle()

    expect(wrapper.get('form').text()).toContain('This name is already used.')
  })

  it('archives an active skill and restores an archived one', async () => {
    const { button } = await mountView()
    mocked.fetchSkills.mockResolvedValue(pageOf([{ ...python, is_active: false }]))

    await button('Archive').trigger('click')
    await settle()
    expect(mocked.archiveSkill.mock.calls[0]![0]).toBe('1')

    await button('Restore').trigger('click')
    await settle()
    expect(mocked.updateSkill).toHaveBeenCalledWith('1', { is_active: true })
  })

  it('debounces search and goes back to the first page', async () => {
    mocked.fetchSkills.mockResolvedValue(pageOf([python], { total: 40, pages: 2 }))
    const { wrapper, button } = await mountView()
    await button('Next').trigger('click')
    await settle()
    expect(mocked.fetchSkills.mock.lastCall![0]).toMatchObject({ page: 2 })

    const input = wrapper.get('input')
    await input.setValue('py')
    await input.setValue('pyt')
    const before = mocked.fetchSkills.mock.calls.length
    await settle(350)

    expect(mocked.fetchSkills.mock.calls.length).toBe(before + 1)
    expect(mocked.fetchSkills.mock.lastCall![0]).toMatchObject({ page: 1, q: 'pyt' })
  })

  it('steps back when the current page no longer exists', async () => {
    mocked.fetchSkills.mockResolvedValue(pageOf([python], { total: 21, pages: 2 }))
    const { button } = await mountView()
    mocked.fetchSkills.mockResolvedValue(pageOf([], { total: 20, pages: 1 }))

    await button('Next').trigger('click')
    await settle()

    expect(mocked.fetchSkills.mock.lastCall![0]).toMatchObject({ page: 1 })
  })
})
