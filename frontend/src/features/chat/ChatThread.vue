<script setup lang="ts">
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import {
  fetchChat,
  fetchMessages,
  markChatRead,
  sendMessage,
  type ChatMessage,
  type ChatMessagePage,
} from '@/api/chats'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { useAuthStore } from '@/stores/auth'

import { chatsKey } from './useChats'

const MAX_LENGTH = 2000

const props = defineProps<{ id: string }>()

const auth = useAuthStore()
const queryClient = useQueryClient()
const root = computed(() => chatsKey(auth.user?.id))

const chat = useQuery({
  queryKey: computed(() => [...root.value, props.id]),
  queryFn: () => fetchChat(props.id),
})
const messagesKey = computed(() => [...root.value, props.id, 'messages'])
const pages = useInfiniteQuery({
  queryKey: messagesKey,
  queryFn: ({ pageParam }) => fetchMessages(props.id, pageParam),
  initialPageParam: undefined as string | undefined,
  getNextPageParam: (last) => last.next_cursor ?? undefined,
})
// Pages come newest first; the screen shows the oldest at the top.
const messages = computed(() =>
  (pages.data.value?.pages.flatMap((page) => page.items) ?? []).slice().reverse(),
)
const days = computed(() => {
  const groups: { day: string; items: ChatMessage[] }[] = []
  for (const message of messages.value) {
    const day = dayLabel(message.created_at)
    const last = groups.at(-1)
    if (last?.day === day) last.items.push(message)
    else groups.push({ day, items: [message] })
  }
  return groups
})

const scroller = ref<HTMLElement | null>(null)
const input = ref<HTMLTextAreaElement | null>(null)
onMounted(() => input.value?.focus())
const text = ref('')
const problem = ref<string | null>(null)

async function toBottom(): Promise<void> {
  await nextTick()
  const el = scroller.value
  if (el) el.scrollTop = el.scrollHeight
}

async function showOlder(): Promise<void> {
  const el = scroller.value
  const before = el?.scrollHeight ?? 0
  await pages.fetchNextPage()
  await nextTick()
  // Keep the message the reader was looking at in place while older ones appear above it.
  if (el) el.scrollTop += el.scrollHeight - before
}

const newest = computed(() => messages.value.at(-1))
watch(
  () => newest.value?.id,
  (id) => {
    if (!id) return
    void toBottom()
    if (!newest.value?.mine) void read()
  },
  { immediate: true },
)

async function read(): Promise<void> {
  try {
    await markChatRead(props.id)
    for (const key of [
      [...root.value, 'list'],
      [...root.value, 'unread'],
      [...root.value, props.id],
    ])
      void queryClient.invalidateQueries({ queryKey: key, exact: true })
  } catch {
    // The badge stays until the next read; nothing the reader has to act on.
  }
}

const send = useMutation({
  mutationFn: (body: string) => sendMessage(props.id, body),
  onMutate: () => (problem.value = null),
  onSuccess: (message) => {
    text.value = ''
    input.value?.focus()
    queryClient.setQueryData<{ pages: ChatMessagePage[]; pageParams: unknown[] }>(
      messagesKey.value,
      (data) => {
        if (!data?.pages.length) return data
        const [first, ...rest] = data.pages
        // The push for this message may have refetched it already.
        if (!first || first.items.some((m) => m.id === message.id)) return data
        return { ...data, pages: [{ ...first, items: [message, ...first.items] }, ...rest] }
      },
    )
    void queryClient.invalidateQueries({ queryKey: [...root.value, 'list'] })
  },
  onError: (error) => (problem.value = toProblem(error).detail),
})

function submit(): void {
  const body = text.value.trim()
  if (body && !send.isPending.value) send.mutate(body)
}

function dayLabel(iso: string): string {
  const date = new Date(iso)
  const today = new Date()
  const yesterday = new Date(today)
  yesterday.setDate(today.getDate() - 1)
  if (date.toDateString() === today.toDateString()) return 'Today'
  if (date.toDateString() === yesterday.toDateString()) return 'Yesterday'
  return date.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'long' })
}

function time(iso: string): string {
  return new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
}
</script>

<template>
  <section
    class="flex h-[calc(100dvh-9rem)] min-h-[24rem] flex-col overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200"
    data-testid="thread"
  >
    <header class="flex items-center gap-3 border-b border-slate-100 px-4 py-3">
      <RouterLink
        :to="{ name: 'chats' }"
        class="rounded-lg px-2 py-1 text-slate-500 hover:bg-slate-100 md:hidden"
        aria-label="All chats"
        >←</RouterLink
      >
      <template v-if="chat.data.value">
        <span
          class="flex size-9 items-center justify-center rounded-full bg-linear-to-br from-indigo-500 to-violet-500 font-semibold text-white uppercase"
          aria-hidden="true"
          >{{ chat.data.value.other_name[0] }}</span
        >
        <div class="min-w-0">
          <h2 class="truncate font-semibold" data-testid="thread-name">
            {{ chat.data.value.other_name }}
          </h2>
          <RouterLink
            v-if="auth.hasRole('mentee')"
            :to="{ name: 'mentor', params: { id: chat.data.value.mentor_id } }"
            class="text-xs text-indigo-700 hover:underline"
            >View profile</RouterLink
          >
        </div>
      </template>
      <span v-else-if="chat.isPending.value" class="h-5 w-40 animate-pulse rounded bg-slate-100" />
    </header>

    <div
      ref="scroller"
      class="flex-1 space-y-4 overflow-y-auto bg-slate-50/60 px-4 py-4"
      aria-live="polite"
    >
      <AlertMessage v-if="chat.error.value || pages.error.value">
        {{ toProblem(chat.error.value ?? pages.error.value).detail }}
      </AlertMessage>
      <p v-else-if="pages.isPending.value" role="status" class="text-center text-slate-500">
        Loading…
      </p>
      <div
        v-else-if="!messages.length"
        class="mx-auto mt-10 max-w-xs animate-fade text-center text-sm text-slate-500"
        data-testid="thread-empty"
      >
        <p class="text-3xl" aria-hidden="true">👋</p>
        <p class="mt-2">
          Say hello. Ask about goals, experience or a good time for the first session.
        </p>
      </div>

      <div v-if="pages.hasNextPage.value" class="text-center">
        <button
          type="button"
          class="rounded-full bg-white px-3 py-1 text-xs text-slate-600 shadow-sm ring-1 ring-slate-200 hover:bg-slate-50"
          :disabled="pages.isFetchingNextPage.value"
          @click="showOlder"
        >
          {{ pages.isFetchingNextPage.value ? 'Loading…' : 'Show older messages' }}
        </button>
      </div>

      <section v-for="group in days" :key="group.day" class="space-y-2">
        <p class="sticky top-0 z-10 text-center">
          <span
            class="rounded-full bg-white/90 px-3 py-0.5 text-xs text-slate-500 shadow-sm ring-1 ring-slate-200 backdrop-blur"
            >{{ group.day }}</span
          >
        </p>
        <div
          v-for="message in group.items"
          :key="message.id"
          :class="['flex animate-rise', message.mine ? 'justify-end' : 'justify-start']"
          data-testid="message"
        >
          <p
            :class="[
              'max-w-[80%] rounded-2xl px-3.5 py-2 whitespace-pre-wrap break-words shadow-sm',
              message.mine
                ? 'rounded-br-sm bg-indigo-600 text-white'
                : 'rounded-bl-sm bg-white text-slate-800 ring-1 ring-slate-200',
            ]"
          >
            {{ message.body }}
            <span
              :class="[
                'ml-2 align-bottom text-[0.65rem]',
                message.mine ? 'text-indigo-200' : 'text-slate-400',
              ]"
              >{{ time(message.created_at) }}</span
            >
          </p>
        </div>
      </section>
    </div>

    <form class="space-y-1 border-t border-slate-100 p-3" novalidate @submit.prevent="submit">
      <AlertMessage v-if="problem">{{ problem }}</AlertMessage>
      <div class="flex items-end gap-2">
        <textarea
          ref="input"
          v-model="text"
          rows="1"
          :maxlength="MAX_LENGTH"
          aria-label="Message"
          placeholder="Write a message"
          class="block max-h-40 min-h-10 w-full resize-none rounded-xl border border-slate-300 bg-white px-3 py-2 shadow-sm field-sizing-content focus:border-indigo-500 focus:ring-2 focus:ring-indigo-200 focus:outline-none"
          @keydown.enter.exact.prevent="submit"
        />
        <BaseButton type="submit" :loading="send.isPending.value" :disabled="!text.trim()"
          >Send</BaseButton
        >
      </div>
      <p class="text-xs text-slate-400">Enter sends, Shift+Enter starts a new line.</p>
    </form>
  </section>
</template>
