<script setup lang="ts">
import { useInfiniteQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import { fetchNotifications, type Notification } from '@/api/notifications'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { useAuthStore } from '@/stores/auth'

import { notificationsKey, useMarkRead, useUnreadCount } from './useNotifications'

const auth = useAuthStore()
const router = useRouter()
const unread = useUnreadCount()
const mark = useMarkRead()

const list = useInfiniteQuery({
  queryKey: computed(() => [...notificationsKey(auth.user?.id), 'list']),
  queryFn: ({ pageParam }) => fetchNotifications(pageParam),
  initialPageParam: undefined as string | undefined,
  getNextPageParam: (last) => last.next_cursor ?? undefined,
})
const items = computed(() => list.data.value?.pages.flatMap((p) => p.items) ?? [])

async function open(notification: Notification): Promise<void> {
  if (!notification.read_at) await mark.one.mutateAsync(notification.id)
  if (notification.link) await router.push(notification.link)
}

const ago = (iso: string) => {
  const minutes = Math.round((Date.now() - Date.parse(iso)) / 60_000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes} min ago`
  if (minutes < 24 * 60) return `${Math.round(minutes / 60)} h ago`
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
}
</script>

<template>
  <main class="mx-auto max-w-2xl space-y-6 p-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-semibold">Notifications</h1>
      <BaseButton
        v-if="unread.data.value"
        variant="secondary"
        :loading="mark.all.isPending.value"
        @click="mark.all.mutate()"
      >
        Mark all as read
      </BaseButton>
    </div>

    <AlertMessage v-if="list.error.value">{{ toProblem(list.error.value).detail }}</AlertMessage>
    <p v-else-if="list.isPending.value" role="status" class="text-slate-600">Loading…</p>
    <p
      v-else-if="!items.length"
      class="rounded-lg border border-dashed border-slate-300 p-8 text-center text-slate-600"
      data-testid="empty"
    >
      Nothing here yet. Booking updates and reminders will show up here.
    </p>
    <ul
      v-else
      class="divide-y divide-slate-200 overflow-hidden rounded-lg bg-white shadow-sm ring-1 ring-slate-200"
    >
      <li v-for="n in items" :key="n.id">
        <button
          type="button"
          data-testid="notification"
          :data-unread="!n.read_at"
          :class="[
            'flex w-full gap-3 px-4 py-3 text-left hover:bg-slate-50',
            !n.read_at && 'bg-indigo-50/60',
          ]"
          @click="open(n)"
        >
          <span
            :class="[
              'mt-2 h-2 w-2 shrink-0 rounded-full',
              n.read_at ? 'bg-transparent' : 'bg-indigo-600',
            ]"
            aria-hidden="true"
          />
          <span class="min-w-0 flex-1">
            <span :class="['block', !n.read_at && 'font-semibold']">{{ n.title }}</span>
            <span class="block text-sm text-slate-600">{{ n.body }}</span>
          </span>
          <time :datetime="n.created_at" class="shrink-0 text-xs text-slate-500">{{
            ago(n.created_at)
          }}</time>
        </button>
      </li>
    </ul>
    <BaseButton
      v-if="list.hasNextPage.value"
      variant="secondary"
      :loading="list.isFetchingNextPage.value"
      @click="list.fetchNextPage()"
    >
      Show older
    </BaseButton>
  </main>
</template>
