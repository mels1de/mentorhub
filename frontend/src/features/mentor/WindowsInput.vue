<script setup lang="ts">
import type { TimeWindow } from '@/api/availability'

import { CLOCK_TIMES, MAX_WINDOWS_PER_DAY, nextWindow } from './availability'

defineProps<{ label: string; emptyText: string }>()
const windows = defineModel<TimeWindow[]>({ required: true })

function add(): void {
  windows.value = [...windows.value, nextWindow(windows.value)]
}

function remove(index: number): void {
  windows.value = windows.value.filter((_, i) => i !== index)
}

function update(index: number, field: keyof TimeWindow, value: string): void {
  windows.value = windows.value.map((w, i) => (i === index ? { ...w, [field]: value } : w))
}

const selectClass = 'rounded-md border border-slate-300 bg-white px-2 py-1 text-sm'
</script>

<template>
  <div class="flex flex-wrap items-start gap-x-4 gap-y-2" :data-testid="`windows-${label}`">
    <span class="w-24 pt-1 text-sm font-medium text-slate-700">{{ label }}</span>
    <div class="flex-1 space-y-2">
      <p v-if="!windows.length" class="pt-1 text-sm text-slate-500">{{ emptyText }}</p>
      <div v-for="(window, index) in windows" :key="index" class="flex items-center gap-2">
        <select
          :value="window.start"
          :aria-label="`${label}, window ${index + 1}, from`"
          :class="selectClass"
          @change="update(index, 'start', ($event.target as HTMLSelectElement).value)"
        >
          <option v-for="time in CLOCK_TIMES.slice(0, -1)" :key="time" :value="time">
            {{ time }}
          </option>
        </select>
        <span aria-hidden="true">–</span>
        <select
          :value="window.end"
          :aria-label="`${label}, window ${index + 1}, to`"
          :class="selectClass"
          @change="update(index, 'end', ($event.target as HTMLSelectElement).value)"
        >
          <option v-for="time in CLOCK_TIMES.slice(1)" :key="time" :value="time">
            {{ time }}
          </option>
        </select>
        <button
          type="button"
          class="text-sm text-slate-500 hover:text-red-700"
          :aria-label="`Remove ${label} window ${index + 1}`"
          @click="remove(index)"
        >
          Remove
        </button>
      </div>
      <button
        v-if="windows.length < MAX_WINDOWS_PER_DAY"
        type="button"
        class="text-sm font-medium text-indigo-600 hover:text-indigo-800"
        @click="add"
      >
        + Add hours
      </button>
    </div>
  </div>
</template>
