<script setup lang="ts">
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { decideReview, fetchModeration, type Decision, type Moderation } from '@/api/moderation'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import SelectMenu from '@/components/ui/SelectMenu.vue'

const STATUSES: readonly { value: Moderation; label: string }[] = [
  { value: 'flagged', label: 'Waiting for a decision' },
  { value: 'rejected', label: 'Hidden' },
  { value: 'approved', label: 'Shown' },
  { value: 'pending', label: 'Not checked yet' },
]
const REASONS: Record<string, string> = {
  insult: 'Insult',
  threat: 'Threat',
  spam: 'Spam',
  personal_data: 'Personal data',
}

const queryClient = useQueryClient()
const status = ref<Moderation>('flagged')
const page = ref(1)
watch(status, () => (page.value = 1))
const error = ref<string | null>(null)

const reviews = useQuery({
  queryKey: computed(() => ['admin', 'reviews', status.value, page.value]),
  queryFn: () => fetchModeration(status.value, page.value),
  placeholderData: keepPreviousData,
})
const decide = useMutation({
  mutationFn: ({ id, decision }: { id: string; decision: Decision }) => decideReview(id, decision),
  onSuccess: async () => {
    error.value = null
    // The last one on a page leaves an empty page behind.
    if (reviews.data.value?.items.length === 1 && page.value > 1) page.value--
    await queryClient.invalidateQueries({ queryKey: ['admin', 'reviews'] })
  },
  onError: (e) => (error.value = toProblem(e).detail),
})
</script>

<template>
  <main class="mx-auto max-w-4xl space-y-4 p-6">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-semibold">Review comments</h1>
        <p class="text-sm text-slate-600">
          AI hides comments that look like a problem. You decide whether they stay hidden.
        </p>
      </div>
      <div class="w-56">
        <SelectMenu v-model="status" :options="STATUSES" label="Status" size="sm" />
      </div>
    </div>
    <AlertMessage v-if="error">{{ error }}</AlertMessage>

    <AlertMessage v-if="reviews.error.value">{{
      toProblem(reviews.error.value).detail
    }}</AlertMessage>
    <p v-else-if="reviews.isPending.value" role="status" class="text-slate-600">Loading…</p>
    <p v-else-if="!reviews.data.value?.total" class="text-slate-600" data-testid="empty">
      {{ status === 'flagged' ? 'Nothing is waiting for you.' : 'No comments here.' }}
    </p>
    <template v-else>
      <article
        v-for="review in reviews.data.value.items"
        :key="review.id"
        class="space-y-3 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200"
        data-testid="review"
      >
        <div class="flex flex-wrap items-center gap-3 text-sm text-slate-600">
          <span
            v-if="review.moderation_reason"
            class="rounded-full bg-amber-100 px-2.5 py-0.5 font-medium text-amber-900"
            >{{ REASONS[review.moderation_reason] ?? review.moderation_reason }}</span
          >
          <span>{{ review.rating }} of 5 stars</span>
          <span>{{ new Date(review.created_at).toLocaleDateString('en-GB') }}</span>
          <RouterLink
            :to="{ name: 'mentor', params: { id: review.mentor_id } }"
            class="text-indigo-700 hover:underline"
            >Mentor</RouterLink
          >
        </div>
        <p class="whitespace-pre-line">{{ review.comment }}</p>
        <div class="flex gap-2">
          <BaseButton
            v-if="review.moderation !== 'approved'"
            variant="secondary"
            :disabled="decide.isPending.value"
            @click="decide.mutate({ id: review.id, decision: 'approved' })"
            >Show comment</BaseButton
          >
          <BaseButton
            v-if="review.moderation !== 'rejected'"
            variant="danger"
            :disabled="decide.isPending.value"
            @click="decide.mutate({ id: review.id, decision: 'rejected' })"
            >{{ review.moderation === 'flagged' ? 'Keep hidden' : 'Hide comment' }}</BaseButton
          >
        </div>
      </article>
      <nav
        v-if="reviews.data.value.pages > 1"
        class="flex items-center justify-between text-sm"
        aria-label="Pagination"
      >
        <span>Page {{ page }} of {{ reviews.data.value.pages }}</span>
        <div class="flex gap-2">
          <BaseButton variant="secondary" :disabled="page <= 1" @click="page--"
            >Previous</BaseButton
          >
          <BaseButton
            variant="secondary"
            :disabled="page >= reviews.data.value.pages"
            @click="page++"
            >Next</BaseButton
          >
        </div>
      </nav>
    </template>
  </main>
</template>
