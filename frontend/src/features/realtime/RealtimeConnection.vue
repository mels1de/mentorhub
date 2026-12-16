<script setup lang="ts">
import { useQueryClient } from '@tanstack/vue-query'
import { onBeforeUnmount, watch } from 'vue'

import { eventsUrl, fetchTicket } from '@/api/realtime'
import { useAuthStore } from '@/stores/auth'
import { useRealtimeStore } from '@/stores/realtime'

const MAX_DELAY_MS = 30_000

const auth = useAuthStore()
const realtime = useRealtimeStore()
const queryClient = useQueryClient()

let socket: WebSocket | null = null
let timer: ReturnType<typeof setTimeout> | undefined
let attempts = 0

function refresh(): void {
  void queryClient.invalidateQueries({ queryKey: ['notifications'] })
  void queryClient.invalidateQueries({ queryKey: ['bookings'] })
  void queryClient.invalidateQueries({ queryKey: ['plans'] })
  void queryClient.invalidateQueries({ queryKey: ['chats'] })
}

async function connect(): Promise<void> {
  clearTimeout(timer)
  if (!auth.isAuthenticated || socket) return
  try {
    const ws = new WebSocket(eventsUrl(await fetchTicket()))
    socket = ws
    ws.onopen = () => {
      attempts = 0
      realtime.connected = true
      refresh() // catch up on anything missed while disconnected
    }
    ws.onmessage = (event: MessageEvent<string>) => {
      const message = JSON.parse(event.data) as { type?: string }
      if (message.type === 'notification') refresh()
      else if (message.type === 'message' || message.type === 'message_read')
        void queryClient.invalidateQueries({ queryKey: ['chats'] })
    }
    ws.onclose = () => {
      if (socket === ws) socket = null
      realtime.connected = false
      retry()
    }
  } catch {
    retry()
  }
}

function retry(): void {
  if (!auth.isAuthenticated) return
  // Exponential backoff with jitter, so a restarted server isn't hit by every tab at once.
  const delay = Math.min(MAX_DELAY_MS, 1000 * 2 ** attempts) * (0.5 + Math.random() / 2)
  attempts += 1
  timer = setTimeout(() => void connect(), delay)
}

function disconnect(): void {
  clearTimeout(timer)
  const ws = socket
  socket = null
  realtime.connected = false
  ws?.close()
}

watch(
  () => auth.isAuthenticated,
  (loggedIn) => (loggedIn ? void connect() : disconnect()),
  { immediate: true },
)
onBeforeUnmount(disconnect)
</script>

<template>
  <span hidden data-testid="realtime" :data-connected="realtime.connected" />
</template>
