import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/api/notifications'
import { useAuthStore } from '@/stores/auth'

import NotificationBell from '../NotificationBell.vue'
import NotificationsView from '../NotificationsView.vue'

vi.mock('@/api/notifications')
const notifications = vi.mocked(api)

function item(id: string, read: boolean): api.Notification {
  return {
    id,
    kind: 'booking_confirmed',
    title: `Title ${id}`,
    body: 'Mon 14 Dec, 18:00-19:00',
    link: '/bookings',
    read_at: read ? '2026-12-10T10:00:00Z' : null,
    created_at: new Date(Date.now() - 5 * 60_000).toISOString(),
  }
}

async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 20))
  await flushPromises()
}

async function mountIt(component: object) {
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
  const stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/notifications', name: 'notifications', component: stub },
      { path: '/bookings', name: 'bookings', component: stub },
    ],
  })
  await router.push('/notifications')
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(component, {
    global: { plugins: [router, [VueQueryPlugin, { queryClient }]] },
  })
  await settle()
  return { wrapper, router }
}

describe('notifications', () => {
  beforeEach(() => {
    vi.resetAllMocks()
  })

  it('shows the unread count on the bell', async () => {
    notifications.fetchUnreadCount.mockResolvedValue(3)
    const { wrapper } = await mountIt(NotificationBell)

    expect(wrapper.get('[data-testid=unread-badge]').text()).toBe('3')
    expect(wrapper.get('[data-testid=bell]').attributes('aria-label')).toBe(
      'Notifications, 3 unread',
    )
  })

  it('hides the badge when everything is read', async () => {
    notifications.fetchUnreadCount.mockResolvedValue(0)
    const { wrapper } = await mountIt(NotificationBell)

    expect(wrapper.find('[data-testid=unread-badge]').exists()).toBe(false)
  })

  it('opens a notification: marks it read and follows its link', async () => {
    notifications.fetchUnreadCount.mockResolvedValue(1)
    notifications.fetchNotifications.mockResolvedValue({
      items: [item('n1', false), item('n2', true)],
      next_cursor: null,
      has_more: false,
    })
    notifications.markRead.mockResolvedValue()
    const { wrapper, router } = await mountIt(NotificationsView)

    const rows = wrapper.findAll('[data-testid=notification]')
    expect(rows.map((r) => r.attributes('data-unread'))).toEqual(['true', 'false'])
    await rows[0]!.trigger('click')
    await settle()

    expect(notifications.markRead).toHaveBeenCalledWith('n1', expect.anything())
    expect(router.currentRoute.value.path).toBe('/bookings')
  })

  it('marks everything as read', async () => {
    notifications.fetchUnreadCount.mockResolvedValue(2)
    notifications.fetchNotifications.mockResolvedValue({
      items: [item('n1', false)],
      next_cursor: null,
      has_more: false,
    })
    notifications.markAllRead.mockResolvedValue(2)
    const { wrapper } = await mountIt(NotificationsView)

    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Mark all as read')!
      .trigger('click')
    await settle()

    expect(notifications.markAllRead).toHaveBeenCalledOnce()
    expect(notifications.fetchUnreadCount).toHaveBeenCalledTimes(2)
  })
})
