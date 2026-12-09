<script setup lang="ts">
import { computed, ref } from 'vue'

import type { Availability, DateRange, OverrideWrite, TimeWindow } from '@/api/availability'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import TextField from '@/components/ui/TextField.vue'

import { problemText, todayIn } from './availability'
import WindowsInput from './WindowsInput.vue'

const props = defineProps<{
  availability: Availability
  set: (body: OverrideWrite) => Promise<unknown>
  clear: (dates: DateRange) => Promise<unknown>
}>()

const today = computed(() => todayIn(props.availability.timezone))
const startDate = ref(today.value)
const endDate = ref(today.value)
const dayOff = ref(true)
const windows = ref<TimeWindow[]>([{ start: '09:00', end: '10:00' }])

const busy = ref(false)
const message = ref<{ tone: 'success' | 'error'; text: string } | null>(null)

async function run(action: () => Promise<unknown>, success: string): Promise<void> {
  busy.value = true
  message.value = null
  try {
    await action()
    message.value = { tone: 'success', text: success }
  } catch (error) {
    message.value = { tone: 'error', text: problemText(toProblem(error)) }
  } finally {
    busy.value = false
  }
}

function submit(): Promise<void> {
  const body = {
    start_date: startDate.value,
    end_date: endDate.value < startDate.value ? startDate.value : endDate.value,
    windows: dayOff.value ? [] : windows.value,
  }
  return run(() => props.set(body), 'Dates saved.')
}

function remove(date: string): Promise<void> {
  return run(() => props.clear({ start_date: date, end_date: date }), 'Back to weekly hours.')
}

function describe(windows: TimeWindow[]): string {
  return windows.length ? windows.map((w) => `${w.start}–${w.end}`).join(', ') : 'Day off'
}
</script>

<template>
  <section class="space-y-4 rounded-lg bg-white p-5 shadow-sm ring-1 ring-slate-200">
    <div>
      <h2 class="text-lg font-semibold">Days off and special hours</h2>
      <p class="text-sm text-slate-600">
        These dates use their own hours instead of the weekly ones.
      </p>
    </div>
    <AlertMessage v-if="message" :tone="message.tone">{{ message.text }}</AlertMessage>

    <form class="space-y-4" novalidate @submit.prevent="submit">
      <div class="grid gap-4 sm:grid-cols-2">
        <TextField v-model="startDate" label="From" type="date" :min="today" />
        <TextField v-model="endDate" label="To" type="date" :min="startDate" />
      </div>
      <fieldset class="flex gap-6 text-sm">
        <legend class="sr-only">Hours on these dates</legend>
        <label class="flex items-center gap-2">
          <input v-model="dayOff" type="radio" :value="true" /> Day off
        </label>
        <label class="flex items-center gap-2">
          <input v-model="dayOff" type="radio" :value="false" /> Special hours
        </label>
      </fieldset>
      <WindowsInput v-if="!dayOff" v-model="windows" label="Hours" empty-text="Add hours" />
      <BaseButton type="submit" :loading="busy">Save dates</BaseButton>
    </form>

    <ul v-if="availability.overrides.length" class="divide-y divide-slate-100">
      <li
        v-for="override in availability.overrides"
        :key="override.date"
        class="flex items-center justify-between py-2 text-sm"
        data-testid="override"
      >
        <span>
          <span class="font-medium">{{ override.date }}</span>
          <span class="text-slate-600"> · {{ describe(override.windows) }}</span>
        </span>
        <button
          type="button"
          class="text-slate-500 hover:text-red-700"
          :disabled="busy"
          @click="remove(override.date)"
        >
          Remove
        </button>
      </li>
    </ul>
    <p v-else class="text-sm text-slate-500">No special dates.</p>
  </section>
</template>
