<script setup lang="ts">
import { computed, ref } from 'vue'

import type { Availability, WeeklyScheduleWrite } from '@/api/availability'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import SelectField from '@/components/ui/SelectField.vue'

import {
  WEEKDAYS,
  browserTimeZone,
  byWeekday,
  problemText,
  timeZones,
  toWeekly,
} from './availability'
import WindowsInput from './WindowsInput.vue'

const props = defineProps<{
  availability: Availability
  save: (body: WeeklyScheduleWrite) => Promise<unknown>
}>()

// A schedule never saved still has the default UTC: suggest the browser's zone instead.
const isNew = props.availability.timezone === 'UTC' && !props.availability.weekly.length
const timezone = ref(isNew ? browserTimeZone() : props.availability.timezone)
const days = ref(byWeekday(props.availability.weekly))
const zoneOptions = computed(() => timeZones(timezone.value).map((z) => ({ value: z, label: z })))

const saving = ref(false)
const message = ref<{ tone: 'success' | 'error'; text: string } | null>(null)

async function submit(): Promise<void> {
  saving.value = true
  message.value = null
  try {
    await props.save({ timezone: timezone.value, weekly: toWeekly(days.value) })
    message.value = { tone: 'success', text: 'Weekly hours saved.' }
  } catch (error) {
    message.value = { tone: 'error', text: problemText(toProblem(error)) }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form
    class="space-y-4 rounded-lg bg-white p-5 shadow-sm ring-1 ring-slate-200"
    novalidate
    @submit.prevent="submit"
  >
    <div>
      <h2 class="text-lg font-semibold">Weekly hours</h2>
      <p class="text-sm text-slate-600">
        When mentees can book you, in your time zone. Mentees see it in theirs.
      </p>
    </div>
    <AlertMessage v-if="message" :tone="message.tone">{{ message.text }}</AlertMessage>
    <SelectField v-model="timezone" label="Time zone" :options="zoneOptions" />
    <WindowsInput
      v-for="(day, index) in WEEKDAYS"
      :key="day"
      v-model="days[index]!"
      :label="day"
      empty-text="Unavailable"
    />
    <BaseButton type="submit" :loading="saving">Save weekly hours</BaseButton>
  </form>
</template>
