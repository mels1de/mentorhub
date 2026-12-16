import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/api/chats'
import { useAuthStore } from '@/stores/auth'

import ChatsView from '../ChatsView.vue'
import MessageButton from '../MessageButton.vue'

vi.mock('@/api/chats')
const chats = vi.mocked(api)

const NOW = new Date().toISOString()

function chat(id: string, unread = 0): api.Chat {
  return {
    id,
    mentor_id: 'm1',
    other_name: `Anna ${id}`,
    last_message: { body: 'See you on Monday', mine: false, created_at: NOW },
    last_message_at: NOW,
    unread,
  }
}

function message(id: string, mine: boolean, body = `text ${id}`): api.ChatMessage {
  return { id, chat_id: 'c1', sender_id: mine ? 'u1' : 'u2', mine, body, created_at: NOW }
}

async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 20))
  await flushPromises()
}

async function mountIt(component: object, path: string, props: Record<string, unknown> = {}) {
  setActivePinia(createPinia())
  const auth = useAuthStore()
  auth.user = {
    id: 'u1',
    email: 'peter@example.com',
    role: 'mentee',
    is_active: true,
    is_email_verified: true,
    is_2fa_enabled: false,
    created_at: '2026-12-01T10:00:00Z',
  }
  auth.accessToken = 'token'
  const stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/messages/:id?', name: 'chats', component: stub },
      { path: '/mentors', name: 'catalog', component: stub },
      { path: '/mentors/:id', name: 'mentor', component: stub },
    ],
  })
  await router.push(path)
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(component, {
    props,
    global: { plugins: [router, [VueQueryPlugin, { queryClient }]] },
  })
  await settle()
  return { wrapper, router }
}

describe('chat', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    chats.markChatRead.mockResolvedValue()
  })

  it('lists chats with what is unread', async () => {
    chats.fetchChats.mockResolvedValue({
      items: [chat('c1', 2), chat('c2')],
      next_cursor: null,
      has_more: false,
    })
    const { wrapper } = await mountIt(ChatsView, '/messages')

    const items = wrapper.findAll('[data-testid=chat-item]')
    expect(items).toHaveLength(2)
    expect(items[0]!.text()).toContain('Anna c1')
    expect(items[0]!.get('[data-testid=chat-unread]').text()).toBe('2')
    expect(items[1]!.find('[data-testid=chat-unread]').exists()).toBe(false)
  })

  it('points a mentee without chats to the catalog', async () => {
    chats.fetchChats.mockResolvedValue({ items: [], next_cursor: null, has_more: false })
    const { wrapper } = await mountIt(ChatsView, '/messages')

    expect(wrapper.get('[data-testid=chats-empty]').text()).toContain('Find a mentor')
  })

  it('shows the thread oldest first, marks it read and sends a message', async () => {
    chats.fetchChats.mockResolvedValue({
      items: [chat('c1', 1)],
      next_cursor: null,
      has_more: false,
    })
    chats.fetchChat.mockResolvedValue(chat('c1', 1))
    chats.fetchMessages.mockResolvedValue({
      // The API gives the newest first.
      items: [
        message('m2', false, 'Sure, Monday works'),
        message('m1', true, 'Hi! Free on Monday?'),
      ],
      next_cursor: null,
      has_more: false,
    })
    chats.sendMessage.mockResolvedValue(message('m3', true, 'Great, see you'))
    const { wrapper } = await mountIt(ChatsView, '/messages/c1', { id: 'c1' })

    const bodies = wrapper.findAll('[data-testid=message]').map((m) => m.text())
    expect(bodies[0]).toContain('Hi! Free on Monday?')
    expect(bodies[1]).toContain('Sure, Monday works')
    expect(wrapper.get('[data-testid=thread-name]').text()).toBe('Anna c1')
    expect(chats.markChatRead).toHaveBeenCalledWith('c1')

    await wrapper.get('textarea').setValue('  Great, see you  ')
    await wrapper.get('form').trigger('submit')
    await settle()

    expect(chats.sendMessage).toHaveBeenCalledWith('c1', 'Great, see you')
    expect(wrapper.findAll('[data-testid=message]').at(-1)!.text()).toContain('Great, see you')
    expect((wrapper.get('textarea').element as HTMLTextAreaElement).value).toBe('')
  })

  it('keeps the text when sending fails', async () => {
    chats.fetchChat.mockResolvedValue(chat('c1'))
    chats.fetchMessages.mockResolvedValue({ items: [], next_cursor: null, has_more: false })
    chats.fetchChats.mockResolvedValue({ items: [], next_cursor: null, has_more: false })
    chats.sendMessage.mockRejectedValue(new Error('offline'))
    const { wrapper } = await mountIt(ChatsView, '/messages/c1', { id: 'c1' })
    expect(wrapper.find('[data-testid=thread-empty]').exists()).toBe(true)

    await wrapper.get('textarea').setValue('Hello')
    await wrapper.get('form').trigger('submit')
    await settle()

    expect((wrapper.get('textarea').element as HTMLTextAreaElement).value).toBe('Hello')
    expect(wrapper.find('[role=alert]').exists()).toBe(true)
  })

  it('opens the chat with a mentor and goes to it', async () => {
    chats.openChat.mockResolvedValue(chat('c9'))
    const { wrapper, router } = await mountIt(MessageButton, '/mentors/m1', {
      target: { mentor_id: 'm1' },
    })

    await wrapper.get('[data-testid=message-button]').trigger('click')
    await settle()

    expect(chats.openChat).toHaveBeenCalledWith({ mentor_id: 'm1' })
    expect(router.currentRoute.value.fullPath).toBe('/messages/c9')
  })
})
