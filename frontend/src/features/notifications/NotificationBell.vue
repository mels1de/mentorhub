<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import { useUnreadCount } from './useNotifications'

const unread = useUnreadCount()
const count = computed(() => unread.data.value ?? 0)
const label = computed(() =>
  count.value ? `Notifications, ${count.value} unread` : 'Notifications, none unread',
)
</script>

<template>
  <RouterLink
    :to="{ name: 'notifications' }"
    :aria-label="label"
    class="relative inline-flex items-center text-slate-700 hover:text-indigo-700"
    data-testid="bell"
  >
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      class="h-5 w-5"
      fill="none"
      stroke="currentColor"
      stroke-width="2"
    >
      <path
        d="M15 17h5l-1.4-1.4A2 2 0 0 1 18 14.2V11a6 6 0 1 0-12 0v3.2c0 .5-.2 1-.6 1.4L4 17h5m6 0a3 3 0 1 1-6 0"
      />
    </svg>
    <span
      v-if="count"
      data-testid="unread-badge"
      class="absolute -right-2 -top-2 min-w-[1.1rem] rounded-full bg-red-600 px-1 text-center text-[0.65rem] font-semibold leading-[1.1rem] text-white"
    >
      {{ count > 99 ? '99+' : count }}
    </span>
  </RouterLink>
</template>
