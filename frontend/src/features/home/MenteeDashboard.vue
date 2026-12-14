<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'

import { fetchMenteeDashboard } from '@/api/dashboard'
import BarList from '@/components/charts/BarList.vue'
import StatTile from '@/components/charts/StatTile.vue'
import WeeklySessions from '@/components/charts/WeeklySessions.vue'
import { useAuthStore } from '@/stores/auth'

import { dollars, hours, statusBars } from './dashboard'
import DashboardShell from './DashboardShell.vue'
import UpcomingSessions from './UpcomingSessions.vue'

const auth = useAuthStore()
// Under 'bookings', so everything that changes a booking refreshes the numbers.
const stats = useQuery({
  queryKey: computed(() => ['bookings', auth.user?.id, 'stats']),
  queryFn: fetchMenteeDashboard,
})
const data = computed(() => stats.data.value)
const card = 'rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200'
</script>

<template>
  <DashboardShell :loading="stats.isPending.value" :error="stats.error.value">
    <div v-if="data" class="space-y-6">
      <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatTile
          label="Upcoming sessions"
          :value="data.upcoming"
          :hint="`${data.by_status.pending ?? 0} waiting for an answer`"
          :to="{ name: 'bookings' }"
          :style="{ '--i': 0 }"
        />
        <StatTile
          label="Completed sessions"
          :value="data.by_status.completed ?? 0"
          :hint="`worth ${dollars(data.amount)}`"
          :to="{ name: 'bookings', query: { period: 'past' } }"
          :style="{ '--i': 1 }"
        />
        <StatTile label="Hours with mentors" :value="hours(data.minutes)" :style="{ '--i': 2 }" />
        <StatTile label="Mentors met" :value="data.people" :style="{ '--i': 3 }" />
      </div>
      <div class="grid gap-6 lg:grid-cols-[3fr_2fr]">
        <div :class="card">
          <WeeklySessions :weeks="data.weeks" amount-label="agreed" />
        </div>
        <UpcomingSessions :class="card" />
      </div>
      <BarList title="All your bookings" :items="statusBars(data)" :class="card" />
    </div>
  </DashboardShell>
</template>
