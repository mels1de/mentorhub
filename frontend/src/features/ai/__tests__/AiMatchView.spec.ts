import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/api/ai'
import type { MentorCard } from '@/api/mentors'

import AiMatchView from '../AiMatchView.vue'

vi.mock('@/api/ai')
const streamMatches = vi.mocked(api.streamMatches)

const mentor = (id: string, name: string) =>
  ({
    id,
    display_name: name,
    headline: 'Engineer',
    hourly_rate: '50.00',
    years_of_experience: 5,
    skills: [],
    reviews_count: 0,
    rating_avg: null,
    avatar_url: null,
  }) as unknown as MentorCard

/** A stream the test feeds by hand. */
function controlled() {
  const body = new TransformStream<api.MatchEvent, api.MatchEvent>()
  const writer = body.writable.getWriter()
  streamMatches.mockImplementation(async function* () {
    const reader = body.readable.getReader()
    while (true) {
      const { done, value } = await reader.read()
      if (done) return
      yield value
    }
  })
  return {
    send: async (event: api.MatchEvent) => {
      await writer.write(event)
      await flushPromises()
    },
    end: async () => {
      await writer.close()
      await flushPromises()
    },
  }
}

async function open() {
  const stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: stub },
      { path: '/mentors', name: 'catalog', component: stub },
      { path: '/mentors/:id', name: 'mentor', component: stub },
    ],
  })
  return mount(AiMatchView, { global: { plugins: [router] } })
}

describe('AiMatchView', () => {
  beforeEach(() => vi.resetAllMocks())

  it('shows the mentors at once and the reasons as they arrive', async () => {
    const stream = controlled()
    const wrapper = await open()
    await wrapper.find('textarea').setValue('  I want to learn Vue  ')
    await wrapper.find('form').trigger('submit')

    await stream.send({ type: 'matches', mentors: [mentor('1', 'Olena'), mentor('2', 'Taras')] })
    const reasons = () => wrapper.findAll('[data-testid="reason"]').map((r) => r.text())
    expect(reasons()).toEqual(Array(2).fill('Writing why this mentor may fit…'))

    await stream.send({ type: 'reason', mentor_id: '1', reason: 'Knows Vue.' })
    await stream.send({ type: 'reason', mentor_id: '2', reason: null })
    await stream.end()

    expect(reasons()[0]).toBe('Knows Vue.')
    expect(reasons()[1]).toContain('No explanation this time')
    expect(streamMatches.mock.calls[0]![0]).toEqual({
      goal: 'I want to learn Vue',
      max_price: null,
    })
  })

  it('checks the form before asking', async () => {
    const wrapper = await open()
    await wrapper.find('textarea').setValue('Vue')
    await wrapper.find('form').trigger('submit')

    expect(wrapper.text()).toContain('at least 10 characters')
    expect(streamMatches).not.toHaveBeenCalled()
  })

  it('says when nobody fits', async () => {
    const stream = controlled()
    const wrapper = await open()
    await wrapper.find('textarea').setValue('I want to learn Vue')
    await wrapper.find('form').trigger('submit')
    await stream.send({ type: 'matches', mentors: [] })
    await stream.end()

    expect(wrapper.find('[data-testid="empty"]').exists()).toBe(true)
  })

  it('stops the answer when the page is left', async () => {
    controlled()
    const wrapper = await open()
    await wrapper.find('textarea').setValue('I want to learn Vue')
    await wrapper.find('form').trigger('submit')
    const signal = streamMatches.mock.calls[0]![1]

    wrapper.unmount()

    expect(signal.aborted).toBe(true)
  })
})
