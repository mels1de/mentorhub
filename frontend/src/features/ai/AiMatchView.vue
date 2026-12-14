<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { streamMatches } from '@/api/ai'
import type { MentorCard } from '@/api/mentors'
import { fieldErrors, toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import TextArea from '@/components/ui/TextArea.vue'
import TextField from '@/components/ui/TextField.vue'
import MentorCardItem from '@/features/catalog/MentorCardItem.vue'

const EXAMPLES = [
  'I know Python basics and want my first backend job.',
  'I want to understand Kubernetes and CI/CD for my work.',
  'I have just become a team lead and need help with managing people.',
]

// A learning plan passes its goal along, in the history entry and not in the URL.
const goal = ref(typeof history.state?.goal === 'string' ? history.state.goal : '')
const maxPrice = ref('')
const errors = ref<Record<string, string>>({})
const problem = ref<string | null>(null)
const searching = ref(false)
const mentors = ref<MentorCard[] | null>(null)
// No key: still being written; null: the AI could not explain this one.
const reasons = ref<Record<string, string | null>>({})
let running: AbortController | null = null

onBeforeUnmount(() => running?.abort())

function validate(): boolean {
  const found: Record<string, string> = {}
  if (goal.value.trim().length < 10) found.goal = 'A sentence or two, at least 10 characters.'
  const price = maxPrice.value.trim()
  if (price && !(Number(price) > 0)) found.max_price = 'Enter a price such as 50.'
  errors.value = found
  return Object.keys(found).length === 0
}

async function search(): Promise<void> {
  if (!validate()) return
  running?.abort()
  const current = new AbortController()
  running = current
  problem.value = null
  mentors.value = null
  reasons.value = {}
  searching.value = true
  try {
    const request = { goal: goal.value.trim(), max_price: maxPrice.value.trim() || null }
    for await (const event of streamMatches(request, current.signal)) {
      if (event.type === 'matches') mentors.value = event.mentors
      else reasons.value[event.mentor_id] = event.reason
    }
  } catch (error) {
    if (current.signal.aborted) return
    const { errors: invalid, detail } = toProblem(error)
    if (invalid.length) errors.value = fieldErrors(toProblem(error))
    else problem.value = detail
  } finally {
    if (running === current) searching.value = false
  }
}
</script>

<template>
  <main class="mx-auto max-w-3xl space-y-6 p-6">
    <header class="space-y-2">
      <h1 class="text-3xl font-semibold">AI match</h1>
      <p class="text-slate-600">
        Describe your goal in your own words, in any language. We find mentors by meaning, not by
        keywords, and explain how each of them can help.
      </p>
    </header>

    <form
      class="space-y-4 rounded-lg bg-white p-5 shadow-sm ring-1 ring-slate-200"
      novalidate
      @submit.prevent="search"
    >
      <TextArea
        v-model="goal"
        label="What do you want to achieve?"
        :rows="3"
        :error="errors.goal"
      />
      <div class="flex flex-wrap gap-2" aria-label="Examples">
        <button
          v-for="example in EXAMPLES"
          :key="example"
          type="button"
          class="rounded-full bg-indigo-50 px-3 py-1 text-left text-sm text-indigo-800 hover:bg-indigo-100"
          @click="goal = example"
        >
          {{ example }}
        </button>
      </div>
      <div class="flex flex-wrap items-end gap-4">
        <TextField
          v-model="maxPrice"
          label="Highest price, $ per hour"
          inputmode="decimal"
          :error="errors.max_price"
        />
        <BaseButton type="submit" :loading="searching">Find my mentors</BaseButton>
      </div>
    </form>

    <AlertMessage v-if="problem">{{ problem }}</AlertMessage>

    <p v-if="searching && !mentors" class="text-slate-600" role="status">Looking for mentors…</p>

    <section v-if="mentors" class="space-y-4" aria-live="polite">
      <p v-if="!mentors.length" data-testid="empty" class="text-slate-600">
        Nobody fits yet. Try a higher price or
        <RouterLink :to="{ name: 'catalog' }" class="text-indigo-700 underline"
          >browse all mentors</RouterLink
        >.
      </p>
      <div
        v-for="(mentor, index) in mentors"
        :key="mentor.id"
        class="stagger"
        :style="{ '--i': index }"
      >
        <MentorCardItem :mentor="mentor" />
        <div
          class="mx-3 rounded-b-lg bg-indigo-50 px-4 py-3 text-sm text-slate-800"
          data-testid="reason"
        >
          <template v-if="reasons[mentor.id]">{{ reasons[mentor.id] }}</template>
          <span v-else-if="mentor.id in reasons || !searching" class="text-slate-500"
            >No explanation this time. Open the profile to see if they fit.</span
          >
          <span v-else class="animate-pulse text-slate-500">Writing why this mentor may fit…</span>
        </div>
      </div>
      <p v-if="mentors.length" class="text-sm text-slate-500">
        Explanations are written by AI and can be wrong. Check the profile before you book.
      </p>
    </section>
  </main>
</template>
