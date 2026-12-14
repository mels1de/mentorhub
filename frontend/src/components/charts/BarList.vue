<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ title: string; items: { label: string; value: number }[] }>()
const empty = computed(() => props.items.every((i) => !i.value))
const max = computed(() => Math.max(...props.items.map((i) => i.value), 1))
</script>

<template>
  <section>
    <h2 class="mb-4 font-semibold">{{ title }}</h2>
    <p v-if="empty" class="text-sm text-slate-500" data-testid="no-data">Nothing to show yet.</p>
    <dl v-else class="space-y-2.5 text-sm">
      <div
        v-for="(item, index) in items"
        :key="item.label"
        class="grid grid-cols-[7.5rem_1fr_2.5rem] items-center gap-3"
        data-testid="bar"
      >
        <dt class="truncate text-slate-700" :title="item.label">{{ item.label }}</dt>
        <dd class="order-last text-right font-medium tabular-nums">{{ item.value }}</dd>
        <span
          class="block h-2.5 origin-left animate-grow-x rounded-r bg-indigo-600"
          :style="{ width: `${(item.value / max) * 100}%`, animationDelay: `${index * 50}ms` }"
          aria-hidden="true"
        />
      </div>
    </dl>
  </section>
</template>
