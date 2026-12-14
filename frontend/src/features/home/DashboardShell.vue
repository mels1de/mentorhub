<script setup lang="ts">
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'

defineProps<{ loading: boolean; error: unknown }>()
</script>

<template>
  <AlertMessage v-if="error">{{ toProblem(error).detail }}</AlertMessage>
  <div v-else-if="loading" role="status" aria-label="Loading your numbers" class="space-y-6">
    <div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
      <div v-for="n in 4" :key="n" class="h-28 animate-pulse rounded-2xl bg-slate-200/70" />
    </div>
    <div class="h-72 animate-pulse rounded-2xl bg-slate-200/70" />
  </div>
  <slot v-else />
</template>
