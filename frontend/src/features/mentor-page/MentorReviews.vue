<script setup lang="ts">
import { useInfiniteQuery } from '@tanstack/vue-query'
import { computed } from 'vue'

import { fetchReviews } from '@/api/mentors'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'

const props = defineProps<{ mentorId: string; count: number }>()

const reviews = useInfiniteQuery({
  queryKey: computed(() => ['mentors', props.mentorId, 'reviews']),
  queryFn: ({ pageParam }) => fetchReviews(props.mentorId, pageParam),
  initialPageParam: undefined as string | undefined,
  getNextPageParam: (last) => last.next_cursor ?? undefined,
})

const items = computed(() => reviews.data.value?.pages.flatMap((p) => p.items) ?? [])
const date = (iso: string) => new Date(iso).toLocaleDateString('en-GB', { dateStyle: 'medium' })
</script>

<template>
  <section class="space-y-4">
    <h2 class="text-lg font-semibold">Reviews ({{ count }})</h2>
    <AlertMessage v-if="reviews.error.value">{{
      toProblem(reviews.error.value).detail
    }}</AlertMessage>
    <p v-else-if="reviews.isPending.value" role="status" class="text-slate-600">Loading reviews…</p>
    <p v-else-if="!items.length" class="text-slate-500">No reviews yet.</p>
    <ul v-else class="space-y-3">
      <li
        v-for="review in items"
        :key="review.id"
        class="rounded-lg bg-white p-4 shadow-sm ring-1 ring-slate-200"
        data-testid="review"
      >
        <div class="flex items-center justify-between text-sm">
          <span class="text-amber-500" :aria-label="`${review.rating} out of 5`">
            {{ '★'.repeat(review.rating)
            }}<span class="text-slate-300">{{ '★'.repeat(5 - review.rating) }}</span>
          </span>
          <time :datetime="review.created_at" class="text-slate-500">{{
            date(review.created_at)
          }}</time>
        </div>
        <p v-if="review.comment" class="mt-2 whitespace-pre-line text-slate-700">
          {{ review.comment }}
        </p>
        <p v-else-if="review.comment_hidden" class="mt-2 text-sm text-slate-500">
          The comment is hidden by moderation.
        </p>
      </li>
    </ul>
    <BaseButton
      v-if="reviews.hasNextPage.value"
      variant="secondary"
      :loading="reviews.isFetchingNextPage.value"
      @click="reviews.fetchNextPage()"
    >
      Show more reviews
    </BaseButton>
  </section>
</template>
