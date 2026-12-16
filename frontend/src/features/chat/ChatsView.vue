<script setup lang="ts">
import { useInfiniteQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import { fetchChats } from '@/api/chats'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import { useAuthStore } from '@/stores/auth'

import ChatThread from './ChatThread.vue'
import { chatsKey } from './useChats'

const props = defineProps<{ id?: string }>()

const auth = useAuthStore()
const list = useInfiniteQuery({
  queryKey: computed(() => [...chatsKey(auth.user?.id), 'list']),
  queryFn: ({ pageParam }) => fetchChats(pageParam),
  initialPageParam: undefined as string | undefined,
  getNextPageParam: (last) => last.next_cursor ?? undefined,
})
const chats = computed(() => list.data.value?.pages.flatMap((page) => page.items) ?? [])

function when(iso: string): string {
  const date = new Date(iso)
  return date.toDateString() === new Date().toDateString()
    ? date.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
    : date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })
}
</script>

<template>
  <main class="mx-auto grid max-w-6xl gap-4 p-4 md:grid-cols-[19rem_1fr] md:p-6">
    <aside :class="['space-y-3', props.id && 'max-md:hidden']" aria-label="Chats">
      <header>
        <h1 class="text-2xl font-semibold">Messages</h1>
        <p class="text-sm text-slate-600">
          {{
            auth.hasRole('mentor')
              ? 'Questions from mentees and talks about your sessions.'
              : 'Talk to mentors before and between sessions.'
          }}
        </p>
      </header>

      <AlertMessage v-if="list.error.value">{{ toProblem(list.error.value).detail }}</AlertMessage>
      <ul v-else-if="list.isPending.value" class="space-y-2" aria-hidden="true">
        <li v-for="n in 4" :key="n" class="h-16 animate-pulse rounded-xl bg-white/70" />
      </ul>
      <div
        v-else-if="!chats.length"
        class="animate-fade rounded-xl border border-dashed border-slate-300 p-5 text-sm text-slate-600"
        data-testid="chats-empty"
      >
        <template v-if="auth.hasRole('mentee')">
          No chats yet. Open a mentor's page and press <strong>Message</strong>.
          <RouterLink :to="{ name: 'catalog' }" class="mt-2 block text-indigo-700 hover:underline"
            >Find a mentor →</RouterLink
          >
        </template>
        <template v-else>No chats yet. Mentees write to you from your profile page.</template>
      </div>

      <ul class="space-y-1">
        <li
          v-for="(chat, index) in chats"
          :key="chat.id"
          class="animate-rise"
          :style="{ animationDelay: `${Math.min(index, 8) * 40}ms` }"
        >
          <RouterLink
            :to="{ name: 'chats', params: { id: chat.id } }"
            :class="[
              'flex items-center gap-3 rounded-xl px-3 py-2.5 transition hover:bg-white hover:shadow-sm',
              chat.id === props.id && 'bg-white shadow-sm ring-1 ring-indigo-200',
            ]"
            data-testid="chat-item"
          >
            <span
              class="flex size-10 shrink-0 items-center justify-center rounded-full bg-linear-to-br from-indigo-500 to-violet-500 font-semibold text-white uppercase"
              aria-hidden="true"
              >{{ chat.other_name[0] }}</span
            >
            <span class="min-w-0 flex-1">
              <span class="flex items-baseline justify-between gap-2">
                <span :class="['truncate', chat.unread ? 'font-semibold' : 'font-medium']">{{
                  chat.other_name
                }}</span>
                <span class="shrink-0 text-xs text-slate-400">{{
                  when(chat.last_message_at)
                }}</span>
              </span>
              <span class="flex items-center justify-between gap-2">
                <span
                  :class="['truncate text-sm', chat.unread ? 'text-slate-800' : 'text-slate-500']"
                >
                  <template v-if="chat.last_message"
                    >{{ chat.last_message.mine ? 'You: ' : ''
                    }}{{ chat.last_message.body }}</template
                  >
                  <em v-else>No messages yet</em>
                </span>
                <span
                  v-if="chat.unread"
                  class="min-w-5 shrink-0 rounded-full bg-indigo-600 px-1.5 text-center text-xs leading-5 font-semibold text-white"
                  :aria-label="`${chat.unread} unread`"
                  data-testid="chat-unread"
                  >{{ chat.unread }}</span
                >
              </span>
            </span>
          </RouterLink>
        </li>
      </ul>
      <button
        v-if="list.hasNextPage.value"
        type="button"
        class="text-sm text-slate-600 hover:underline"
        @click="list.fetchNextPage()"
      >
        Show more
      </button>
    </aside>

    <ChatThread v-if="props.id" :id="props.id" :key="props.id" />
    <section
      v-else
      class="hidden h-[calc(100dvh-9rem)] min-h-[24rem] place-items-center rounded-2xl border border-dashed border-slate-300 text-center text-slate-500 md:grid"
    >
      <div class="animate-fade">
        <p class="text-4xl" aria-hidden="true">💬</p>
        <p class="mt-2">Choose a chat on the left.</p>
      </div>
    </section>
  </main>
</template>
