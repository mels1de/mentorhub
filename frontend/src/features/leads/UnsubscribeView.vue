<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'

import { unsubscribe } from '@/api/leads'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'

const route = useRoute()
const lead = computed(() => (typeof route.query.lead === 'string' ? route.query.lead : ''))
const token = computed(() => (typeof route.query.token === 'string' ? route.query.token : ''))
const state = ref<'idle' | 'busy' | 'done'>('idle')
const error = ref<string | null>(null)

// Only a click unsubscribes: mail scanners open links on their own.
async function confirm(): Promise<void> {
  state.value = 'busy'
  error.value = null
  try {
    await unsubscribe(lead.value, token.value)
    state.value = 'done'
  } catch (e) {
    error.value = toProblem(e).detail
    state.value = 'idle'
  }
}
</script>

<template>
  <main class="mx-auto max-w-md space-y-4 p-6">
    <h1 class="text-2xl font-semibold">Unsubscribe</h1>
    <AlertMessage v-if="!lead || !token">This link is incomplete.</AlertMessage>
    <AlertMessage v-else-if="state === 'done'" tone="success" data-testid="done">
      You won't get any more mentor suggestions from us.
    </AlertMessage>
    <template v-else>
      <p class="text-slate-600">Stop the emails with mentor suggestions?</p>
      <AlertMessage v-if="error">{{ error }}</AlertMessage>
      <BaseButton :loading="state === 'busy'" @click="confirm">Unsubscribe</BaseButton>
    </template>
  </main>
</template>
