<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{ name: string; url?: string | null; size?: 'md' | 'lg' }>(),
  {
    url: null,
    size: 'md',
  },
)

const initials = computed(() =>
  props.name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join(''),
)
const box = computed(() => (props.size === 'lg' ? 'h-28 w-28 text-3xl' : 'h-16 w-16 text-xl'))
</script>

<template>
  <img
    v-if="url"
    :src="url"
    :alt="`Photo of ${name}`"
    :class="['shrink-0 rounded-full object-cover', box]"
  />
  <span
    v-else
    aria-hidden="true"
    :class="[
      'flex shrink-0 items-center justify-center rounded-full bg-indigo-100 font-semibold text-indigo-700',
      box,
    ]"
  >
    {{ initials }}
  </span>
</template>
