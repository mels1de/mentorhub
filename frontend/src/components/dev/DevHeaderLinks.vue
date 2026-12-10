<script setup lang="ts">
import { RouterLink } from 'vue-router'

import { MAILBOX_URL } from '@/lib/devTools'
</script>

<template>
  <a
    :href="MAILBOX_URL"
    target="_blank"
    rel="noopener"
    data-testid="dev-mailbox-link"
    class="rounded border border-dashed border-amber-400 bg-amber-50 px-2 py-0.5 text-amber-900"
    title="Local test mailbox (dev only)"
  >
    Dev mailbox
  </a>
  <RouterLink :to="{ name: 'status' }" class="text-amber-900 hover:underline">Dev tools</RouterLink>
</template>
