import { useMutation, useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import { fetchChatUnread, openChat, type ChatOpen } from '@/api/chats'
import { UNREAD_POLL_MS } from '@/features/notifications/useNotifications'
import { useAuthStore } from '@/stores/auth'
import { useRealtimeStore } from '@/stores/realtime'

export function chatsKey(userId: string | undefined) {
  return ['chats', userId] as const
}

export function useChatUnread() {
  const auth = useAuthStore()
  const realtime = useRealtimeStore()
  return useQuery({
    queryKey: computed(() => [...chatsKey(auth.user?.id), 'unread']),
    queryFn: fetchChatUnread,
    enabled: computed(() => auth.hasRole('mentee', 'mentor')),
    refetchInterval: computed(() => (realtime.connected ? false : UNREAD_POLL_MS)),
    refetchIntervalInBackground: false,
  })
}

/** Find or start the chat, then go to it. */
export function useOpenChat() {
  const router = useRouter()
  return useMutation({
    mutationFn: (body: ChatOpen) => openChat(body),
    onSuccess: (chat) => router.push({ name: 'chats', params: { id: chat.id } }),
  })
}
