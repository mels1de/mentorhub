<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'

import { fetchAdminDashboard } from '@/api/dashboard'
import BarList from '@/components/charts/BarList.vue'
import StatTile from '@/components/charts/StatTile.vue'
import WeeklySessions from '@/components/charts/WeeklySessions.vue'

import { dollars, hours, statusBars } from './dashboard'
import DashboardShell from './DashboardShell.vue'

const stats = useQuery({ queryKey: ['admin', 'stats'], queryFn: fetchAdminDashboard })
const data = computed(() => stats.data.value)
const people = computed(() => Object.values(data.value?.users ?? {}).reduce((a, b) => a + b, 0))
const card = 'rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200'
</script>

<template>
  <DashboardShell :loading="stats.isPending.value" :error="stats.error.value">
    <div v-if="data" class="space-y-6">
      <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatTile
          label="Users"
          :value="people"
          :hint="`${data.users.mentee ?? 0} mentees, ${data.users.mentor ?? 0} mentors`"
          :to="{ name: 'admin-users' }"
          :style="{ '--i': 0 }"
        />
        <StatTile
          label="Published mentors"
          :value="data.published_mentors"
          :to="{ name: 'catalog' }"
          :style="{ '--i': 1 }"
        />
        <StatTile
          label="Completed sessions"
          :value="data.sessions.by_status.completed ?? 0"
          :hint="`${hours(data.sessions.minutes)} h, worth ${dollars(data.sessions.amount)}`"
          :style="{ '--i': 2 }"
        />
        <StatTile
          label="New leads"
          :value="data.leads_30_days"
          hint="Last 30 days"
          :to="{ name: 'admin-leads' }"
          :style="{ '--i': 3 }"
        />
      </div>
      <div :class="card"><WeeklySessions :weeks="data.sessions.weeks" amount-label="agreed" /></div>
      <div class="grid gap-6 md:grid-cols-2">
        <BarList title="All bookings" :items="statusBars(data.sessions)" :class="card" />
        <BarList
          title="Skills with the most mentors"
          :items="data.top_skills.map((s) => ({ label: s.name, value: s.mentors }))"
          :class="card"
        />
      </div>
    </div>
  </DashboardShell>
</template>
