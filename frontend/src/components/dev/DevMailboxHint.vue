<script setup lang="ts">
import { MAILBOX_URL } from '@/lib/devTools'
</script>

<template>
  <p
    data-testid="dev-mailbox-hint"
    class="rounded-md border border-dashed border-amber-400 bg-amber-50 px-3 py-2 text-sm text-amber-900"
  >
    Dev: emails don't leave this machine.
    <a :href="MAILBOX_URL" target="_blank" rel="noopener" class="font-medium underline">
      Open the mailbox
    </a>
  </p>
</template>
