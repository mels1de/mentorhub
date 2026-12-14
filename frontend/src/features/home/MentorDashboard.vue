<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import { fetchMentorDashboard } from '@/api/dashboard'
import { toProblem } from '@/api/problem'
import BarList from '@/components/charts/BarList.vue'
import StatTile from '@/components/charts/StatTile.vue'
import WeeklySessions from '@/components/charts/WeeklySessions.vue'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import { useAuthStore } from '@/stores/auth'

import { dollars, hours, statusBars } from './dashboard'
import DashboardShell from './DashboardShell.vue'
import UpcomingSessions from './UpcomingSessions.vue'

const auth = useAuthStore()
const stats = useQuery({
  queryKey: computed(() => ['bookings', auth.user?.id, 'stats']),
  queryFn: fetchMentorDashboard,
  retry: (count, error) => toProblem(error).status !== 404 && count < 2,
})
const data = computed(() => stats.data.value)
const noProfile = computed(() => stats.error.value && toProblem(stats.error.value).status === 404)
const ratings = computed(() =>
  [5, 4, 3, 2, 1].map((stars) => ({
    label: `${stars} ${stars === 1 ? 'star' : 'stars'}`,
    value: data.value?.ratings[stars] ?? 0,
  })),
)
const card = 'rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200'
</script>

<template>
  <div v-if="noProfile" :class="[card, 'animate-rise space-y-3 p-8 text-center']">
    <h2 class="text-lg font-semibold">Create your mentor profile</h2>
    <p class="text-slate-600">Mentees can find and book you once it is published.</p>
    <RouterLink
      :to="{ name: 'mentor-profile' }"
      class="inline-block rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-indigo-700"
      >Fill in the profile</RouterLink
    >
  </div>
  <DashboardShell v-else :loading="stats.isPending.value" :error="stats.error.value">
    <div v-if="data" class="space-y-6">
      <AlertMessage v-if="!data.is_published" tone="info">
        Your profile is hidden, so nobody can book you.
        <RouterLink :to="{ name: 'mentor-profile' }" class="font-medium underline"
          >Publish it</RouterLink
        >
      </AlertMessage>
      <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatTile
          label="Waiting for your answer"
          :value="data.sessions.by_status.pending ?? 0"
          :to="{ name: 'bookings' }"
          :style="{ '--i': 0 }"
        />
        <StatTile
          label="Upcoming sessions"
          :value="data.sessions.upcoming"
          :to="{ name: 'bookings' }"
          :style="{ '--i': 1 }"
        />
        <StatTile
          label="Completed sessions"
          :value="data.sessions.by_status.completed ?? 0"
          :hint="`${hours(data.sessions.minutes)} h with ${data.sessions.people} ${data.sessions.people === 1 ? 'mentee' : 'mentees'}`"
          :to="{ name: 'bookings', query: { period: 'past' } }"
          :style="{ '--i': 2 }"
        />
        <StatTile
          label="Agreed for those sessions"
          :value="dollars(data.sessions.amount)"
          hint="Paid outside MentorHub"
          :style="{ '--i': 3 }"
        />
      </div>
      <div class="grid gap-6 lg:grid-cols-[3fr_2fr]">
        <div :class="card">
          <WeeklySessions :weeks="data.sessions.weeks" amount-label="agreed" />
        </div>
        <UpcomingSessions :class="card" />
      </div>
      <div class="grid gap-6 md:grid-cols-2">
        <BarList
          :title="
            data.rating_avg
              ? `Rating ${Number(data.rating_avg).toFixed(1)} from ${data.reviews_count} ${data.reviews_count === 1 ? 'review' : 'reviews'}`
              : 'No reviews yet'
          "
          :items="ratings"
          :class="card"
        />
        <BarList title="All requests" :items="statusBars(data.sessions)" :class="card" />
      </div>
    </div>
  </DashboardShell>
</template>
