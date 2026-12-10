<script setup lang="ts">
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { createBooking, fetchFreeTime } from '@/api/bookings'
import type { Mentor } from '@/api/mentors'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { useAuthStore } from '@/stores/auth'

import {
  DURATIONS,
  addDays,
  byLocalDay,
  estimate,
  startTimes,
  weekStart,
  type Duration,
} from './slots'

const MAX_WEEKS_AHEAD = 8 // the API books up to 60 days ahead

const props = defineProps<{ mentor: Mentor }>()

const auth = useAuthStore()
const route = useRoute()
const queryClient = useQueryClient()

const week = ref(0)
const duration = ref<Duration>(60)
const selected = ref<Date | null>(null)
const note = ref('')
const outcome = ref<{ tone: 'success' | 'error'; text: string } | null>(null)

const range = computed(() => {
  const start = weekStart(week.value)
  return { start, end: addDays(start, 7) }
})
const freeTimeKey = computed(() => [
  'mentors',
  props.mentor.id,
  'free-time',
  range.value.start.toISOString(),
])

const canBook = computed(() => auth.hasRole('mentee'))
const freeTime = useQuery({
  queryKey: freeTimeKey,
  queryFn: () => fetchFreeTime(props.mentor.id, range.value.start, range.value.end),
})

const days = computed(() =>
  byLocalDay(startTimes(freeTime.data.value?.windows ?? [], duration.value)),
)
watch([week, duration], () => (selected.value = null))

const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone
const dayLabel = (day: string) =>
  new Date(`${day}T12:00:00`).toLocaleDateString(undefined, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  })
const time = (d: Date) => d.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
const ends = computed(() =>
  selected.value ? new Date(selected.value.getTime() + duration.value * 60_000) : null,
)

const MESSAGES: Record<string, string> = {
  slot_taken: 'Someone has just booked this time. Please pick another.',
  mentee_busy: 'You already have a session at this time.',
  slot_unavailable: 'This time is no longer available. Please pick another.',
}

const book = useMutation({
  mutationFn: () =>
    createBooking({
      mentor_id: props.mentor.id,
      start: selected.value!.toISOString(),
      duration_minutes: duration.value,
      note: note.value.trim() || null,
    }),
  onSuccess: () => {
    outcome.value = {
      tone: 'success',
      text: 'Request sent. The mentor will confirm or decline it.',
    }
    selected.value = null
    note.value = ''
  },
  onError: (error) => {
    const problem = toProblem(error)
    outcome.value = {
      tone: 'error',
      text: (problem.code && MESSAGES[problem.code]) || problem.detail,
    }
  },
  // Booked or not, the free time may have changed.
  onSettled: () =>
    queryClient.invalidateQueries({ queryKey: ['mentors', props.mentor.id, 'free-time'] }),
})
</script>

<template>
  <section
    class="space-y-4 rounded-lg bg-white p-5 shadow-sm ring-1 ring-slate-200"
    data-testid="booking-panel"
  >
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <h2 class="text-lg font-semibold">Book a session</h2>
      <span class="text-sm text-slate-500">Times in your zone: {{ timeZone }}</span>
    </div>

    <AlertMessage v-if="outcome" :tone="outcome.tone">
      {{ outcome.text }}
      <RouterLink
        v-if="outcome.tone === 'success'"
        :to="{ name: 'bookings' }"
        class="font-medium underline"
      >
        My bookings
      </RouterLink>
    </AlertMessage>

    <div class="flex flex-wrap items-center gap-2" role="group" aria-label="Session length">
      <button
        v-for="minutes in DURATIONS"
        :key="minutes"
        type="button"
        :aria-pressed="duration === minutes"
        :class="[
          'rounded-full px-3 py-1 text-sm ring-1',
          duration === minutes
            ? 'bg-indigo-600 text-white ring-indigo-600'
            : 'ring-slate-300 hover:bg-slate-50',
        ]"
        @click="duration = minutes"
      >
        {{ minutes }} min
      </button>
    </div>

    <div class="flex items-center justify-between">
      <BaseButton variant="secondary" :disabled="week === 0" @click="week--">← Earlier</BaseButton>
      <span class="text-sm font-medium">
        {{ dayLabel(range.start.toLocaleDateString('en-CA')) }} –
        {{ dayLabel(addDays(range.end, -1).toLocaleDateString('en-CA')) }}
      </span>
      <BaseButton variant="secondary" :disabled="week >= MAX_WEEKS_AHEAD" @click="week++"
        >Later →</BaseButton
      >
    </div>

    <AlertMessage v-if="freeTime.error.value">{{
      toProblem(freeTime.error.value).detail
    }}</AlertMessage>
    <p v-else-if="freeTime.isPending.value" role="status" class="text-slate-600">
      Loading free time…
    </p>
    <p v-else-if="!days.size" class="text-slate-500" data-testid="no-slots">
      No free time this week. Try later dates.
    </p>
    <ul v-else class="space-y-3">
      <li v-for="[day, starts] in days" :key="day" class="flex flex-wrap items-start gap-3">
        <span class="w-28 pt-1 text-sm font-medium text-slate-700">{{ dayLabel(day) }}</span>
        <div class="flex flex-1 flex-wrap gap-2">
          <button
            v-for="start in starts"
            :key="start.toISOString()"
            type="button"
            data-testid="slot"
            :aria-pressed="selected?.getTime() === start.getTime()"
            :class="[
              'rounded-md px-2.5 py-1 text-sm ring-1',
              selected?.getTime() === start.getTime()
                ? 'bg-indigo-600 text-white ring-indigo-600'
                : 'ring-slate-300 hover:bg-indigo-50',
            ]"
            @click="selected = start"
          >
            {{ time(start) }}
          </button>
        </div>
      </li>
    </ul>

    <div
      v-if="selected && ends"
      class="space-y-3 border-t border-slate-200 pt-4"
      data-testid="confirm"
    >
      <p>
        <span class="font-medium"
          >{{ dayLabel(selected.toLocaleDateString('en-CA')) }}, {{ time(selected) }}–{{
            time(ends)
          }}</span
        >
        · ${{ estimate(mentor.hourly_rate, duration) }}
      </p>
      <template v-if="canBook">
        <textarea
          v-model="note"
          maxlength="1000"
          rows="2"
          placeholder="What would you like to discuss? (optional)"
          class="block w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
        />
        <BaseButton :loading="book.isPending.value" @click="book.mutate()"
          >Request booking</BaseButton
        >
      </template>
      <p v-else-if="!auth.isAuthenticated" class="text-sm">
        <RouterLink
          :to="{ name: 'login', query: { redirect: route.fullPath } }"
          class="font-medium text-indigo-700 underline"
        >
          Log in as a mentee
        </RouterLink>
        to book this time.
      </p>
      <p v-else class="text-sm text-slate-600">Only mentee accounts can book sessions.</p>
    </div>
  </section>
</template>
