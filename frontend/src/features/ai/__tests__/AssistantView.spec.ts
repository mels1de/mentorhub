import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/api/ai'

import AssistantView from '../AssistantView.vue'

vi.mock('@/api/ai')
const mocked = vi.mocked(api)

const turn = (position: number, question: string, answer: string): api.Turn => ({
  position,
  question,
  answer,
  sources: [{ number: 1, title: 'How do I cancel?', content: 'Press Cancel.' }],
  created_at: '2026-12-14T10:00:00Z',
})

function answerWith(...events: api.ChatEvent[]): void {
  mocked.streamAnswer.mockImplementation(async function* () {
    yield* events
  })
}

async function open(path = '/assistant') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/assistant/:id?', name: 'assistant', component: AssistantView, props: true }],
  })
  await router.push(path)
  const wrapper = mount(
    { template: '<RouterView />' },
    {
      global: {
        plugins: [
          router,
          createPinia(),
          [
            VueQueryPlugin,
            { queryClient: new QueryClient({ defaultOptions: { queries: { retry: false } } }) },
          ],
        ],
      },
    },
  )
  await flushPromises()
  return { wrapper, router }
}

describe('AssistantView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    mocked.fetchConversations.mockResolvedValue({ items: [], next_cursor: null, has_more: false })
  })

  it('shows the answer with its sources and keeps the conversation', async () => {
    const { wrapper, router } = await open()
    answerWith(
      { type: 'delta', text: 'Press ' },
      { type: 'done', conversation_id: 'c1', turn: turn(1, 'How to cancel?', 'Press Cancel [1].') },
    )
    await wrapper.find('textarea').setValue('How to cancel?')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(wrapper.get('[data-testid=turn]').text()).toContain('Press Cancel [1].')
    expect(wrapper.get('[data-testid=source]').text()).toContain('How do I cancel?')
    expect(router.currentRoute.value.params.id).toBe('c1')
    expect(mocked.fetchConversation).not.toHaveBeenCalled()

    await wrapper.find('textarea').setValue('And then?')
    await wrapper.find('form').trigger('submit')
    expect(mocked.streamAnswer.mock.calls[1]![0]).toEqual({
      question: 'And then?',
      conversation_id: 'c1',
    })
  })

  it.each([
    ['the model fails', [{ type: 'failed', detail: 'The model is down.' }], 'The model is down.'],
    ['the stream breaks off', [{ type: 'delta', text: 'Pre' }], 'connection was lost'],
  ] as [string, api.ChatEvent[], string][])(
    'gives the question back when %s',
    async (_, events, message) => {
      const { wrapper } = await open()
      answerWith(...events)
      await wrapper.find('textarea').setValue('How to cancel?')
      await wrapper.find('form').trigger('submit')
      await flushPromises()

      expect(wrapper.get('[role=alert]').text()).toContain(message)
      expect(wrapper.find('textarea').element.value).toBe('How to cancel?')
      expect(wrapper.find('[data-testid=turn]').exists()).toBe(false)
    },
  )

  it('opens an earlier conversation and deletes it', async () => {
    mocked.fetchConversations.mockResolvedValue({
      items: [{ id: 'c1', title: 'How to cancel?', updated_at: '2026-12-14T10:00:00Z' }],
      next_cursor: null,
      has_more: false,
    })
    mocked.fetchConversation.mockResolvedValue({
      id: 'c1',
      title: 'How to cancel?',
      updated_at: '2026-12-14T10:00:00Z',
      turns: [turn(1, 'How to cancel?', 'Press Cancel [1].')],
    })
    mocked.deleteConversation.mockResolvedValue()
    const { wrapper, router } = await open('/assistant/c1')
    expect(wrapper.findAll('[data-testid=turn]')).toHaveLength(1)

    await wrapper.get('[aria-label="Delete: How to cancel?"]').trigger('click')
    await flushPromises()

    expect(mocked.deleteConversation.mock.calls[0]![0]).toBe('c1')
    expect(router.currentRoute.value.path).toBe('/assistant')
    expect(wrapper.find('[data-testid=turn]').exists()).toBe(false)
  })
})
