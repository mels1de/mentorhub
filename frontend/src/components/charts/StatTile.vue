<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'

defineProps<{ label: string; value: string | number; hint?: string; to?: RouteLocationRaw }>()
</script>

<template>
  <component
    :is="to ? 'RouterLink' : 'div'"
    :to="to"
    :class="[
      'stagger block rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200',
      to && 'transition hover:-translate-y-0.5 hover:shadow-md hover:ring-indigo-300',
    ]"
    data-testid="stat"
  >
    <p class="text-sm text-slate-600">{{ label }}</p>
    <p class="mt-1 text-3xl font-semibold">{{ value }}</p>
    <p v-if="hint" class="mt-1 text-xs text-slate-500">{{ hint }}</p>
  </component>
</template>
