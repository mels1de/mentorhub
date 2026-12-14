<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import { listBookings } from '@/api/bookings'
import { toProblem } from '@/api/problem'
import { STATUS_STYLES } from '@/features/bookings/actions'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const isMentor = computed(() => auth.hasRole('mentor'))

// Under the 'bookings' key: confirming or cancelling anywhere refreshes this list too.
const upcoming = useQuery({
  queryKey: computed(() => ['bookings', auth.user?.id, 'next']),
  queryFn: () => listBookings({ period: 'upcoming', limit: 4, status: ['pending', 'confirmed'] }),
})
const items = computed(() => upcoming.data.value?.items ?? [])

const when = (iso: string) =>
  new Date(iso).toLocaleString('en-GB', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
</script>

<template>
  <section>
    <div class="mb-4 flex items-baseline justify-between">
      <h2 class="font-semibold">Next sessions</h2>
      <RouterLink :to="{ name: 'bookings' }" class="text-sm text-indigo-700 hover:underline"
        >All bookings</RouterLink
      >
    </div>
    <p v-if="upcoming.error.value" class="text-sm text-red-700">
      {{ toProblem(upcoming.error.value).detail }}
    </p>
    <p v-else-if="upcoming.isPending.value" role="status" class="text-sm text-slate-500">
      Loading…
    </p>
    <p v-else-if="!items.length" class="text-sm text-slate-600" data-testid="no-sessions">
      Nothing planned.
      <RouterLink
        v-if="!isMentor"
        :to="{ name: 'catalog' }"
        class="font-medium text-indigo-700 underline"
        >Find a mentor</RouterLink
      >
    </p>
    <ul v-else class="divide-y divide-slate-100">
      <li
        v-for="(item, index) in items"
        :key="item.id"
        class="stagger flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
        :style="{ '--i': index }"
      >
        <div class="min-w-0">
          <p class="truncate font-medium">
            {{ isMentor ? 'Session with a mentee' : item.mentor.display_name }}
          </p>
          <p class="text-sm text-slate-600">
            {{ when(item.start) }} · {{ item.duration_minutes }} min
          </p>
        </div>
        <span
          :class="[
            'rounded-full px-2.5 py-0.5 text-xs font-medium capitalize',
            STATUS_STYLES[item.status],
          ]"
          >{{ item.status }}</span
        >
      </li>
    </ul>
  </section>
</template>
