<script setup lang="ts">
import { useInfiniteQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { listBookings, type Period } from '@/api/bookings'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { useAuthStore } from '@/stores/auth'

import BookingItem from './BookingItem.vue'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const period = computed<Period>(() => (route.query.period === 'past' ? 'past' : 'upcoming'))
const viewer = computed(() => (auth.hasRole('mentor') ? 'mentor' : 'mentee'))

const bookings = useInfiniteQuery({
  queryKey: computed(() => ['bookings', auth.user?.id, period.value]),
  queryFn: ({ pageParam }) =>
    listBookings({ period: period.value, limit: 10, ...(pageParam ? { cursor: pageParam } : {}) }),
  initialPageParam: undefined as string | undefined,
  getNextPageParam: (last) => last.next_cursor ?? undefined,
})
const items = computed(() => bookings.data.value?.pages.flatMap((p) => p.items) ?? [])

const tab = (value: Period) =>
  void router.replace({ query: value === 'past' ? { period: 'past' } : {} })
</script>

<template>
  <main class="mx-auto max-w-3xl space-y-6 p-6">
    <h1 class="text-2xl font-semibold">My bookings</h1>
    <div class="flex gap-2" role="tablist">
      <button
        v-for="value in ['upcoming', 'past'] as const"
        :key="value"
        type="button"
        role="tab"
        :aria-selected="period === value"
        :class="[
          'rounded-md px-4 py-2 text-sm font-medium capitalize',
          period === value
            ? 'bg-indigo-600 text-white'
            : 'bg-white ring-1 ring-slate-300 hover:bg-slate-50',
        ]"
        @click="tab(value)"
      >
        {{ value }}
      </button>
    </div>

    <AlertMessage v-if="bookings.error.value">{{
      toProblem(bookings.error.value).detail
    }}</AlertMessage>
    <p v-else-if="bookings.isPending.value" role="status" class="text-slate-600">
      Loading bookings…
    </p>
    <div
      v-else-if="!items.length"
      class="rounded-lg border border-dashed border-slate-300 p-8 text-center text-slate-600"
      data-testid="empty"
    >
      <template v-if="period === 'upcoming'">
        No upcoming sessions.
        <RouterLink
          v-if="viewer === 'mentee'"
          :to="{ name: 'catalog' }"
          class="font-medium text-indigo-700 underline"
        >
          Find a mentor
        </RouterLink>
      </template>
      <template v-else>No past sessions yet.</template>
    </div>
    <div v-else class="space-y-3">
      <BookingItem v-for="booking in items" :key="booking.id" :booking="booking" :viewer="viewer" />
      <BaseButton
        v-if="bookings.hasNextPage.value"
        variant="secondary"
        :loading="bookings.isFetchingNextPage.value"
        @click="bookings.fetchNextPage()"
      >
        Show more
      </BaseButton>
    </div>
  </main>
</template>
