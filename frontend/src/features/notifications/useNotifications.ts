import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed } from 'vue'

import { fetchUnreadCount, markAllRead, markRead } from '@/api/notifications'
import { useAuthStore } from '@/stores/auth'
import { useRealtimeStore } from '@/stores/realtime'

/** How often the badge asks the API while the WebSocket is down. */
export const UNREAD_POLL_MS = 30_000

export function notificationsKey(userId: string | undefined) {
  return ['notifications', userId] as const
}

export function useUnreadCount() {
  const auth = useAuthStore()
  const realtime = useRealtimeStore()
  return useQuery({
    queryKey: computed(() => [...notificationsKey(auth.user?.id), 'unread']),
    queryFn: fetchUnreadCount,
    enabled: computed(() => auth.isAuthenticated),
    // Pushes arrive over the WebSocket; polling is only the fallback while it is down.
    refetchInterval: computed(() => (realtime.connected ? false : UNREAD_POLL_MS)),
    // A hidden tab doesn't need a fresh badge; it refetches when it becomes visible.
    refetchIntervalInBackground: false,
  })
}

export function useMarkRead() {
  const auth = useAuthStore()
  const queryClient = useQueryClient()
  const onSuccess = () =>
    queryClient.invalidateQueries({ queryKey: notificationsKey(auth.user?.id) })
  return {
    one: useMutation({ mutationFn: markRead, onSuccess }),
    all: useMutation({ mutationFn: markAllRead, onSuccess }),
  }
}
