<script setup lang="ts">
import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/vue-query'
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import {
  deleteConversation,
  fetchConversation,
  fetchConversations,
  streamAnswer,
  type Turn,
} from '@/api/ai'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{ id?: string }>()

const EXAMPLES = [
  'How do I cancel a session?',
  'How do I pay a mentor?',
  'How do I prepare for my first session?',
]

const auth = useAuthStore()
const router = useRouter()
const queryClient = useQueryClient()

const listKey = computed(() => ['conversations', auth.user?.id])
const list = useInfiniteQuery({
  queryKey: listKey,
  queryFn: ({ pageParam }) => fetchConversations(pageParam),
  initialPageParam: undefined as string | undefined,
  getNextPageParam: (last) => last.next_cursor ?? undefined,
})
const conversations = computed(() => list.data.value?.pages.flatMap((p) => p.items) ?? [])

const question = ref('')
const turns = ref<Turn[]>([])
const pending = ref<{ question: string; answer: string } | null>(null)
const problem = ref<string | null>(null)
const loading = ref(false)
const bottom = ref<HTMLElement | null>(null)
// Which conversation is on the screen; ahead of the route while a new one gets its id.
let shown: string | undefined
let running: AbortController | null = null

onBeforeUnmount(() => running?.abort())

watch(
  () => props.id,
  async (id) => {
    if (id === shown) return
    running?.abort()
    shown = id
    turns.value = []
    pending.value = null
    problem.value = null
    loading.value = Boolean(id)
    if (!id) return
    try {
      const conversation = await fetchConversation(id)
      if (shown === id) turns.value = conversation.turns
    } catch (error) {
      if (shown === id) problem.value = toProblem(error).detail
    } finally {
      if (shown === id) loading.value = false
    }
    void scrollDown()
  },
  { immediate: true },
)

async function scrollDown(): Promise<void> {
  await nextTick()
  bottom.value?.scrollIntoView?.({ block: 'end' })
}

async function ask(text = question.value): Promise<void> {
  const asked = text.trim()
  if (asked.length < 2 || pending.value || loading.value) return
  const current = new AbortController()
  running = current
  problem.value = null
  question.value = ''
  pending.value = { question: asked, answer: '' }
  void scrollDown()
  // Until the server confirms the answer, the question can be lost: give it back.
  const fail = (detail: string) => {
    problem.value = detail
    question.value = asked
  }
  let finished = false
  try {
    const request = { question: asked, conversation_id: shown ?? null }
    for await (const event of streamAnswer(request, current.signal)) {
      if (event.type === 'delta') {
        pending.value.answer += event.text
        void scrollDown()
        continue
      }
      finished = true
      if (event.type === 'failed') {
        fail(event.detail)
        continue
      }
      turns.value.push(event.turn)
      shown = event.conversation_id
      void router.replace({ name: 'assistant', params: { id: event.conversation_id } })
      void queryClient.invalidateQueries({ queryKey: listKey.value })
    }
    if (!finished) fail('The connection was lost. Please ask again.')
  } catch (error) {
    if (!current.signal.aborted) fail(toProblem(error).detail)
  } finally {
    if (running === current) {
      running = null
      pending.value = null
    }
  }
}

const remove = useMutation({
  mutationFn: deleteConversation,
  onSuccess: (_, id) => {
    void queryClient.invalidateQueries({ queryKey: listKey.value })
    if (id === shown) void router.replace({ name: 'assistant', params: { id: '' } })
  },
  onError: (error) => (problem.value = toProblem(error).detail),
})
</script>

<template>
  <main class="mx-auto grid max-w-5xl gap-6 p-6 md:grid-cols-[15rem_1fr]">
    <aside class="space-y-3" aria-label="Conversations">
      <RouterLink
        :to="{ name: 'assistant', params: { id: '' } }"
        class="block rounded-md bg-white px-4 py-2 text-center text-sm font-medium shadow-sm ring-1 ring-slate-300 hover:bg-slate-50"
        >New conversation</RouterLink
      >
      <p v-if="list.error.value" class="text-sm text-red-700">
        {{ toProblem(list.error.value).detail }}
      </p>
      <p v-else-if="list.data.value && !conversations.length" class="text-sm text-slate-500">
        Your conversations will be kept here.
      </p>
      <ul class="space-y-1">
        <li v-for="item in conversations" :key="item.id" class="group flex items-center">
          <RouterLink
            :to="{ name: 'assistant', params: { id: item.id } }"
            :class="[
              'min-w-0 flex-1 truncate rounded-md px-3 py-2 text-sm hover:bg-slate-100',
              item.id === id && 'bg-indigo-50 font-medium text-indigo-800',
            ]"
            :title="item.title"
            >{{ item.title }}</RouterLink
          >
          <button
            type="button"
            class="rounded px-2 py-1 text-slate-400 hover:text-red-700"
            :aria-label="`Delete: ${item.title}`"
            :disabled="remove.isPending.value"
            @click="remove.mutate(item.id)"
          >
            ×
          </button>
        </li>
      </ul>
      <button
        v-if="list.hasNextPage.value"
        type="button"
        class="text-sm text-slate-600 hover:underline"
        @click="list.fetchNextPage()"
      >
        Show older
      </button>
    </aside>

    <section class="flex min-h-[70vh] flex-col gap-4">
      <header>
        <h1 class="text-2xl font-semibold">Assistant</h1>
        <p class="text-sm text-slate-600">
          Answers questions about MentorHub from our help articles, in your language.
        </p>
      </header>

      <div class="flex-1 space-y-6" aria-live="polite" :aria-busy="Boolean(pending)">
        <p v-if="loading" role="status" class="text-slate-600">Loading…</p>
        <div
          v-else-if="!turns.length && !pending && !problem"
          class="space-y-2"
          data-testid="empty"
        >
          <p class="text-slate-600">Try one of these:</p>
          <button
            v-for="example in EXAMPLES"
            :key="example"
            type="button"
            class="mr-2 rounded-full bg-indigo-50 px-3 py-1 text-sm text-indigo-800 hover:bg-indigo-100"
            @click="ask(example)"
          >
            {{ example }}
          </button>
        </div>

        <article v-for="turn in turns" :key="turn.position" class="space-y-3" data-testid="turn">
          <p
            class="ml-auto w-fit max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-indigo-600 px-4 py-2 text-white"
          >
            {{ turn.question }}
          </p>
          <div
            class="max-w-[85%] space-y-2 rounded-2xl rounded-bl-sm bg-white px-4 py-3 shadow-sm ring-1 ring-slate-200"
          >
            <p class="whitespace-pre-wrap">{{ turn.answer }}</p>
            <details
              v-for="source in turn.sources"
              :key="source.number"
              class="text-sm text-slate-600"
              data-testid="source"
            >
              <summary class="cursor-pointer hover:text-slate-900">
                [{{ source.number }}] {{ source.title }}
              </summary>
              <p class="mt-1 whitespace-pre-wrap border-l-2 border-slate-200 pl-3">
                {{ source.content }}
              </p>
            </details>
          </div>
        </article>

        <article v-if="pending" class="space-y-3" data-testid="pending">
          <p
            class="ml-auto w-fit max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-indigo-600 px-4 py-2 text-white"
          >
            {{ pending.question }}
          </p>
          <p
            class="w-fit max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-bl-sm bg-white px-4 py-3 shadow-sm ring-1 ring-slate-200"
          >
            <template v-if="pending.answer">{{ pending.answer }}</template>
            <span v-else class="animate-pulse text-slate-500">Reading the help articles…</span>
          </p>
        </article>
        <AlertMessage v-if="problem">{{ problem }}</AlertMessage>
        <div ref="bottom" />
      </div>

      <form
        class="sticky bottom-0 space-y-1 bg-slate-50 pb-4 pt-2"
        novalidate
        @submit.prevent="ask()"
      >
        <div class="flex items-end gap-2">
          <textarea
            v-model="question"
            rows="2"
            maxlength="1000"
            aria-label="Your question"
            placeholder="Ask about MentorHub"
            class="block w-full resize-none rounded-lg border border-slate-300 bg-white px-3 py-2 shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            @keydown.enter.exact.prevent="ask()"
          />
          <BaseButton type="submit" :loading="Boolean(pending)">Ask</BaseButton>
        </div>
        <p class="text-xs text-slate-500">
          Answers are written by AI and can be wrong. Open the sources to check.
        </p>
      </form>
    </section>
  </main>
</template>
