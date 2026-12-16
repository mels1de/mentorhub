import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as realtimeApi from '@/api/realtime'
import { useAuthStore } from '@/stores/auth'
import { useRealtimeStore } from '@/stores/realtime'

import RealtimeConnection from '../RealtimeConnection.vue'

vi.mock('@/api/realtime', async (original) => ({
  ...(await original<typeof realtimeApi>()),
  fetchTicket: vi.fn<() => Promise<string>>(),
}))
const api = vi.mocked(realtimeApi)

class FakeSocket {
  static all: FakeSocket[] = []
  onopen: (() => void) | null = null
  onmessage: ((event: MessageEvent<string>) => void) | null = null
  onclose: (() => void) | null = null
  closed = false
  constructor(public url: string) {
    FakeSocket.all.push(this)
  }
  close() {
    this.closed = true
  }
  open() {
    this.onopen?.()
  }
  send(data: object) {
    this.onmessage?.({ data: JSON.stringify(data) } as MessageEvent<string>)
  }
  drop() {
    this.onclose?.()
  }
}

async function mountLoggedIn() {
  setActivePinia(createPinia())
  const auth = useAuthStore()
  auth.user = {
    id: 'u1',
    email: 'a@example.com',
    role: 'mentee',
    is_active: true,
    is_email_verified: true,
    is_2fa_enabled: false,
    created_at: '2026-12-01T10:00:00Z',
  }
  auth.accessToken = 'token'
  const queryClient = new QueryClient()
  const invalidate = vi.spyOn(queryClient, 'invalidateQueries')
  const wrapper = mount(RealtimeConnection, {
    global: { plugins: [[VueQueryPlugin, { queryClient }]] },
  })
  await flushPromises()
  return { wrapper, auth, invalidate, realtime: useRealtimeStore() }
}

const keys = (spy: { mock: { calls: unknown[][] } }) =>
  spy.mock.calls.map((call) => (call[0] as { queryKey: string[] }).queryKey[0])

describe('RealtimeConnection', () => {
  beforeEach(() => {
    FakeSocket.all = []
    vi.stubGlobal('WebSocket', FakeSocket)
    api.fetchTicket.mockResolvedValue('t1')
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.useRealTimers()
  })

  it('opens a socket with a fresh ticket and refreshes on a notification', async () => {
    const { realtime, invalidate } = await mountLoggedIn()
    const [socket] = FakeSocket.all

    expect(socket!.url).toMatch(/^ws:\/\/.+\/ws\/events\?ticket=t1$/)
    socket!.open()
    expect(realtime.connected).toBe(true)
    invalidate.mockClear()

    socket!.send({ type: 'ping' })
    expect(invalidate).not.toHaveBeenCalled()
    socket!.send({ type: 'notification' })
    expect(keys(invalidate)).toEqual(['notifications', 'bookings', 'plans', 'chats'])

    invalidate.mockClear()
    socket!.send({ type: 'message', chat_id: 'c1' })
    expect(keys(invalidate)).toEqual(['chats'])
  })

  it('reconnects with a new ticket after the connection drops', async () => {
    vi.useFakeTimers()
    const { realtime } = await mountLoggedIn()
    FakeSocket.all[0]!.open()
    api.fetchTicket.mockResolvedValue('t2')

    FakeSocket.all[0]!.drop()
    expect(realtime.connected).toBe(false)
    await vi.advanceTimersByTimeAsync(1000)

    expect(FakeSocket.all).toHaveLength(2)
    expect(FakeSocket.all[1]!.url).toContain('ticket=t2')
  })

  it('closes on logout and stays closed', async () => {
    vi.useFakeTimers()
    const { auth } = await mountLoggedIn()
    FakeSocket.all[0]!.open()

    auth.user = null
    auth.accessToken = null
    await flushPromises()
    await vi.advanceTimersByTimeAsync(60_000)

    expect(FakeSocket.all[0]!.closed).toBe(true)
    expect(FakeSocket.all).toHaveLength(1)
  })

  it('builds ws and wss URLs from the page address', () => {
    const page = (protocol: string) => ({ protocol, host: 'app.test' }) as Location

    expect(realtimeApi.eventsUrl('a b', page('http:'))).toBe('ws://app.test/ws/events?ticket=a%20b')
    expect(realtimeApi.eventsUrl('x', page('https:'))).toBe('wss://app.test/ws/events?ticket=x')
  })
})
