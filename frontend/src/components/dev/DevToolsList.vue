<script setup lang="ts">
import { DEV_TOOLS } from '@/lib/devTools'
</script>

<template>
  <section data-testid="dev-tools" class="mt-6">
    <h2 class="mb-2 text-sm font-semibold text-amber-900">Developer tools (local only)</h2>
    <ul
      class="divide-y divide-amber-200 rounded-lg border border-dashed border-amber-400 bg-amber-50"
    >
      <li v-for="tool in DEV_TOOLS" :key="tool.url" class="flex justify-between gap-4 px-4 py-2">
        <a :href="tool.url" target="_blank" rel="noopener" class="font-medium underline">
          {{ tool.name }}
        </a>
        <span class="text-sm text-amber-900">{{ tool.description }}</span>
      </li>
    </ul>
  </section>
</template>
