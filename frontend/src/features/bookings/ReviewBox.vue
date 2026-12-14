<script setup lang="ts">
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, ref } from 'vue'

import { createReview, deleteReview, fetchBookingReview, updateReview } from '@/api/bookings'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'

const EDIT_DAYS = 7

const props = defineProps<{ bookingId: string; mentorId: string; canWrite: boolean }>()
const queryClient = useQueryClient()

const key = computed(() => ['bookings', props.bookingId, 'review'])
const review = useQuery({ queryKey: key, queryFn: () => fetchBookingReview(props.bookingId) })

const editing = ref(false)
const rating = ref(5)
const comment = ref('')
const error = ref<string | null>(null)

const editable = computed(() => {
  const created = review.data.value?.created_at
  return props.canWrite && !!created && Date.now() - Date.parse(created) < EDIT_DAYS * 86_400_000
})

function startEdit(): void {
  rating.value = review.data.value?.rating ?? 5
  comment.value = review.data.value?.comment ?? ''
  editing.value = true
}

const refresh = async () => {
  editing.value = false
  error.value = null
  await queryClient.invalidateQueries({ queryKey: key.value })
  // The mentor's rating and review list changed too.
  await queryClient.invalidateQueries({ queryKey: ['mentors', props.mentorId] })
}
const onError = (e: unknown) => (error.value = toProblem(e).detail)

const save = useMutation({
  mutationFn: () => {
    const body = { rating: rating.value, comment: comment.value.trim() || null }
    const existing = review.data.value
    return existing ? updateReview(existing.id, body) : createReview(props.bookingId, body)
  },
  onSuccess: refresh,
  onError,
})
const remove = useMutation({
  mutationFn: () => deleteReview(review.data.value!.id),
  onSuccess: refresh,
  onError,
})
</script>

<template>
  <div class="space-y-2 rounded-md bg-slate-50 p-3" data-testid="review-box">
    <AlertMessage v-if="error">{{ error }}</AlertMessage>
    <p v-if="review.isPending.value" class="text-sm text-slate-500">Loading review…</p>

    <form
      v-else-if="editing || (!review.data.value && canWrite)"
      class="space-y-2"
      @submit.prevent="save.mutate()"
    >
      <div class="flex items-center gap-1" role="radiogroup" aria-label="Rating">
        <button
          v-for="star in 5"
          :key="star"
          type="button"
          role="radio"
          :aria-checked="rating === star"
          :aria-label="`${star} out of 5`"
          :class="['text-2xl leading-none', star <= rating ? 'text-amber-500' : 'text-slate-300']"
          @click="rating = star"
        >
          ★
        </button>
      </div>
      <textarea
        v-model="comment"
        maxlength="2000"
        rows="2"
        placeholder="How did the session go? (optional)"
        class="block w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
      />
      <div class="flex gap-2">
        <BaseButton type="submit" :loading="save.isPending.value">
          {{ review.data.value ? 'Save review' : 'Leave a review' }}
        </BaseButton>
        <BaseButton v-if="editing" variant="secondary" @click="editing = false">Cancel</BaseButton>
      </div>
    </form>

    <div v-else-if="review.data.value" class="space-y-1 text-sm">
      <p>
        <span class="text-amber-500">{{ '★'.repeat(review.data.value.rating) }}</span><span
          class="text-slate-300"
          >{{ '★'.repeat(5 - review.data.value.rating) }}</span
        >
        <span class="ml-2 text-slate-500">{{ canWrite ? 'Your review' : 'Mentee review' }}</span>
      </p>
      <p v-if="review.data.value.comment" class="whitespace-pre-line text-slate-700">
        {{ review.data.value.comment }}
      </p>
      <p v-if="review.data.value.comment_hidden" class="text-slate-500">
        {{
          canWrite
            ? 'This comment is hidden by moderation. Only you can see it.'
            : 'The comment is hidden by moderation.'
        }}
      </p>
      <div v-if="editable" class="flex gap-3 pt-1">
        <button type="button" class="text-indigo-700 hover:underline" @click="startEdit">
          Edit
        </button>
        <button type="button" class="text-red-700 hover:underline" @click="remove.mutate()">
          Delete
        </button>
      </div>
    </div>
    <p v-else class="text-sm text-slate-500">No review yet.</p>
  </div>
</template>
