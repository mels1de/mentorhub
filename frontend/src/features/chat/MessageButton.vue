<script setup lang="ts">
import { toProblem } from '@/api/problem'
import type { ChatOpen } from '@/api/chats'
import BaseButton from '@/components/ui/BaseButton.vue'

import { useOpenChat } from './useChats'

const props = withDefaults(
  defineProps<{ target: ChatOpen; variant?: 'primary' | 'secondary'; label?: string }>(),
  { variant: 'secondary', label: 'Message' },
)

const open = useOpenChat()
</script>

<template>
  <span class="inline-flex flex-col gap-1">
    <BaseButton
      :variant="props.variant"
      :loading="open.isPending.value"
      data-testid="message-button"
      @click="open.mutate(props.target)"
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        class="mr-1.5 size-4"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
      >
        <path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z" />
      </svg>
      {{ props.label }}
    </BaseButton>
    <span v-if="open.error.value" role="alert" class="text-xs text-red-700">{{
      toProblem(open.error.value).detail
    }}</span>
  </span>
</template>
