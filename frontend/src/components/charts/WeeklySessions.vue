<script setup lang="ts">
import { computed, ref } from 'vue'

import type { WeekStats } from '@/api/dashboard'

const props = defineProps<{ weeks: WeekStats[]; amountLabel: string }>()

const active = ref<number | null>(null)

/** Four equal steps ending on a round number, so the axis never reads 0 / 1.75 / 3.5. */
const top = computed(() => {
  const max = Math.max(...props.weeks.map((w) => w.sessions), 0)
  return Math.max(4, Math.ceil(max / 4) * 4)
})
const ticks = computed(() => [4, 3, 2, 1, 0].map((n) => (top.value / 4) * n))

// The API sends a plain date: read it as UTC, or west of Greenwich it becomes Sunday.
const day = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    timeZone: 'UTC',
  })
const total = computed(() => props.weeks.reduce((sum, w) => sum + w.sessions, 0))
const describe = (w: WeekStats) =>
  `Week of ${day(w.start)}: ${w.sessions} ${w.sessions === 1 ? 'session' : 'sessions'}, ${amountText(w)}`
const amountText = (w: WeekStats) => `$${Number(w.amount).toFixed(0)} ${props.amountLabel}`
</script>

<template>
  <figure>
    <figcaption class="mb-4">
      <h2 class="font-semibold">Completed sessions per week</h2>
      <p class="text-sm text-slate-600">{{ total }} in the last {{ weeks.length }} weeks</p>
    </figcaption>
    <p
      v-if="!total"
      class="flex h-44 items-center justify-center rounded-xl bg-slate-50 px-6 text-center text-sm text-slate-500"
      data-testid="no-data"
    >
      Completed sessions will show up here.
    </p>
    <div v-else class="flex gap-3">
      <div
        class="flex h-44 flex-col justify-between text-right text-xs tabular-nums text-slate-500"
        aria-hidden="true"
      >
        <span v-for="tick in ticks" :key="tick" class="-my-2 leading-4">{{ tick }}</span>
      </div>
      <div class="min-w-0 flex-1">
        <div class="relative h-44" @pointerleave="active = null">
          <div class="absolute inset-0 flex flex-col justify-between" aria-hidden="true">
            <span
              v-for="tick in ticks"
              :key="tick"
              :class="['h-px', tick === 0 ? 'bg-slate-300' : 'bg-slate-100']"
            />
          </div>
          <ul class="absolute inset-0 flex">
            <li
              v-for="(week, index) in weeks"
              :key="week.start"
              class="relative flex flex-1 items-end justify-center rounded outline-offset-0"
              tabindex="0"
              role="img"
              :aria-label="describe(week)"
              data-testid="week"
              @pointerenter="active = index"
              @focus="active = index"
              @blur="active = null"
            >
              <span
                :class="[
                  'w-3/5 max-w-6 origin-bottom animate-grow-y rounded-t transition-colors',
                  active === index ? 'bg-indigo-500' : 'bg-indigo-600',
                ]"
                :style="{
                  height: `${(week.sessions / top) * 100}%`,
                  animationDelay: `${index * 30}ms`,
                }"
              />
              <span
                v-if="active === index"
                :class="[
                  'pointer-events-none absolute bottom-full z-10 mb-1 w-max rounded-lg bg-white px-3 py-2 text-left text-xs shadow-lg ring-1 ring-slate-200',
                  index < 2 ? 'left-0' : index > weeks.length - 3 ? 'right-0' : '',
                ]"
                aria-hidden="true"
              >
                <strong class="block text-sm"
                  >{{ week.sessions }} {{ week.sessions === 1 ? 'session' : 'sessions' }}</strong
                >
                <span class="block text-slate-600">{{ amountText(week) }}</span>
                <span class="block text-slate-500">Week of {{ day(week.start) }}</span>
              </span>
            </li>
          </ul>
        </div>
        <div class="mt-2 flex text-xs text-slate-500" aria-hidden="true">
          <span
            v-for="(week, index) in weeks"
            :key="week.start"
            class="flex-1 text-center whitespace-nowrap"
            ><template v-if="(weeks.length - 1 - index) % 3 === 0">{{
              day(week.start)
            }}</template></span
          >
        </div>
      </div>
    </div>
    <details v-if="total" class="mt-3 text-sm">
      <summary class="text-slate-600 hover:text-slate-900">Show as a table</summary>
      <table class="mt-2 w-full max-w-sm text-left tabular-nums">
        <thead class="text-slate-500">
          <tr>
            <th class="py-1 font-medium">Week of</th>
            <th class="py-1 text-right font-medium">Sessions</th>
            <th class="py-1 text-right font-medium capitalize">{{ amountLabel }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="week in weeks" :key="week.start" class="border-t border-slate-100">
            <td class="py-1">{{ day(week.start) }}</td>
            <td class="py-1 text-right">{{ week.sessions }}</td>
            <td class="py-1 text-right">${{ Number(week.amount).toFixed(0) }}</td>
          </tr>
        </tbody>
      </table>
    </details>
  </figure>
</template>
