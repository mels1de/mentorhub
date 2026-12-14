<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { fetchPlatformStats } from '@/api/dashboard'
import { searchMentors } from '@/api/mentors'
import MentorCardItem from '@/features/catalog/MentorCardItem.vue'

const STEPS = [
  {
    title: 'Say what you want to learn',
    text: 'Search by skill, price or city, or describe your goal and let AI suggest mentors.',
  },
  {
    title: 'Book a time that suits you',
    text: 'Pick a time from the mentor’s calendar. It is shown in your own time zone.',
  },
  {
    title: 'Meet and grow',
    text: 'We remind you both before the session. Afterwards you can leave a review.',
  },
]

const router = useRouter()
const q = ref('')

// Decoration: if either request fails, the page simply goes without that part.
const stats = useQuery({ queryKey: ['platform'], queryFn: fetchPlatformStats, staleTime: 300_000 })
const top = useQuery({
  queryKey: ['mentors', 'top'],
  queryFn: ({ signal }) => searchMentors({ sort: 'rating', size: 3, page: 1 }, signal),
})
const numbers = computed(() => {
  const s = stats.data.value
  if (!s?.mentors) return []
  return [
    { value: s.mentors, label: 'mentors' },
    { value: s.sessions, label: 'sessions completed' },
    ...(s.rating_avg
      ? [{ value: Number(s.rating_avg).toFixed(1), label: `average of ${s.reviews} reviews` }]
      : []),
  ]
})

function search(): void {
  const text = q.value.trim()
  void router.push({ name: 'catalog', query: text ? { q: text } : {} })
}
</script>

<template>
  <main>
    <section
      class="relative overflow-hidden bg-linear-to-br from-indigo-700 via-indigo-600 to-violet-600 text-white"
    >
      <div
        class="absolute -right-24 -top-24 size-96 rounded-full bg-white/10 blur-3xl"
        aria-hidden="true"
      />
      <div class="relative mx-auto max-w-5xl space-y-8 px-6 py-20 text-center sm:py-28">
        <h1 class="animate-rise text-4xl font-bold tracking-tight text-balance sm:text-6xl">
          Learn faster with someone who has done it
        </h1>
        <p class="stagger mx-auto max-w-2xl text-lg text-indigo-100" :style="{ '--i': 2 }">
          One-to-one sessions with working engineers, designers and leads. Find the right person,
          book an hour, get unstuck.
        </p>
        <form
          class="stagger mx-auto flex max-w-xl gap-2 rounded-2xl bg-white p-2 shadow-2xl"
          :style="{ '--i': 4 }"
          role="search"
          @submit.prevent="search"
        >
          <input
            v-model="q"
            type="search"
            aria-label="Search mentors"
            placeholder="Python, career change, system design…"
            class="min-w-0 flex-1 rounded-xl px-4 py-2 text-slate-900 outline-none"
          />
          <button
            type="submit"
            class="rounded-xl bg-indigo-600 px-5 py-2.5 font-medium transition hover:bg-indigo-700"
          >
            Search
          </button>
        </form>
        <div
          v-if="stats.data.value?.top_skills.length"
          class="flex flex-wrap justify-center gap-2"
          data-testid="top-skills"
        >
          <RouterLink
            v-for="(skill, index) in stats.data.value.top_skills.slice(0, 6)"
            :key="skill.id"
            :to="{ name: 'catalog', query: { skill: skill.id } }"
            class="stagger rounded-full bg-white/15 px-3 py-1 text-sm transition hover:bg-white/25"
            :style="{ '--i': index }"
            >{{ skill.name }}</RouterLink
          >
        </div>
      </div>
    </section>

    <div class="mx-auto max-w-6xl space-y-16 px-6 py-12">
      <dl v-if="numbers.length" class="grid gap-4 text-center sm:grid-cols-3" data-testid="numbers">
        <div
          v-for="(item, index) in numbers"
          :key="item.label"
          class="stagger flex flex-col-reverse rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200"
          :style="{ '--i': index }"
        >
          <dt class="text-slate-600">{{ item.label }}</dt>
          <dd class="text-4xl font-semibold text-indigo-700">{{ item.value }}</dd>
        </div>
      </dl>

      <section class="space-y-6">
        <h2 class="text-center text-2xl font-semibold">How it works</h2>
        <ol class="grid gap-6 md:grid-cols-3">
          <li
            v-for="(step, index) in STEPS"
            :key="step.title"
            class="stagger rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200"
            :style="{ '--i': index }"
          >
            <span
              class="mb-4 flex size-10 items-center justify-center rounded-xl bg-indigo-100 font-semibold text-indigo-700"
              aria-hidden="true"
              >{{ index + 1 }}</span
            >
            <h3 class="font-semibold">{{ step.title }}</h3>
            <p class="mt-1 text-slate-600">{{ step.text }}</p>
          </li>
        </ol>
      </section>

      <section v-if="top.data.value?.items.length" class="space-y-6" data-testid="top-mentors">
        <div class="flex items-baseline justify-between">
          <h2 class="text-2xl font-semibold">Top rated mentors</h2>
          <RouterLink :to="{ name: 'catalog' }" class="text-indigo-700 hover:underline"
            >See all</RouterLink
          >
        </div>
        <div class="space-y-3">
          <MentorCardItem
            v-for="(mentor, index) in top.data.value.items"
            :key="mentor.id"
            :mentor="mentor"
            class="stagger"
            :style="{ '--i': index }"
          />
        </div>
      </section>

      <section
        class="flex flex-col items-center gap-4 rounded-3xl bg-slate-900 px-6 py-12 text-center text-white"
      >
        <h2 class="text-2xl font-semibold">Not sure who you need?</h2>
        <p class="max-w-xl text-slate-300">
          Tell us about your goal, no account needed, and we will email you.
        </p>
        <div class="flex flex-wrap justify-center gap-3">
          <RouterLink
            :to="{ name: 'get-matched' }"
            class="rounded-xl bg-white px-5 py-2.5 font-medium text-slate-900 transition hover:bg-slate-100"
            >Get matched</RouterLink
          >
          <RouterLink
            :to="{ name: 'register' }"
            class="rounded-xl px-5 py-2.5 font-medium ring-1 ring-white/40 transition hover:bg-white/10"
            >Create an account</RouterLink
          >
        </div>
      </section>
    </div>
  </main>
</template>
