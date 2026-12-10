<script setup lang="ts">
defineProps<{ rating: string | null; count: number }>()
</script>

<template>
  <span v-if="rating" class="inline-flex items-center gap-1 text-sm" data-testid="rating">
    <span aria-hidden="true" class="text-amber-500">★</span>
    <span class="font-medium">{{ Number(rating).toFixed(1) }}</span>
    <span class="text-slate-500">({{ count }} {{ count === 1 ? 'review' : 'reviews' }})</span>
  </span>
  <span v-else class="text-sm text-slate-500" data-testid="rating">New mentor</span>
</template>
