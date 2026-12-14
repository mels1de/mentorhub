<script setup lang="ts">
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, ref, watch } from 'vue'

import { fetchNotes, saveNotes, shareSummary, type SessionNotes } from '@/api/notes'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import TextArea from '@/components/ui/TextArea.vue'

const POLL_MS = 2000
const MIN_LENGTH = 20
const MAX_TASKS = 8

const props = defineProps<{ bookingId: string; isMentor: boolean }>()
const queryClient = useQueryClient()

const key = computed(() => ['bookings', props.bookingId, 'notes'])
const query = useQuery({
  queryKey: key,
  queryFn: () => fetchNotes(props.bookingId),
  refetchInterval: (q) => (q.state.data?.status === 'pending' ? POLL_MS : false),
})
const saved = computed(() => query.data.value)

const mode = ref<'closed' | 'notes' | 'summary'>('closed')
const notes = ref('')
const summary = ref('')
const tasks = ref('')
const error = ref<string | null>(null)

const taskList = computed(() =>
  tasks.value
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean),
)

function editNotes(): void {
  notes.value = saved.value?.notes ?? ''
  error.value = null
  mode.value = 'notes'
}
function editSummary(): void {
  summary.value = saved.value?.summary ?? ''
  tasks.value = saved.value?.action_items.join('\n') ?? ''
  error.value = null
  mode.value = 'summary'
}
function done(result: SessionNotes): void {
  error.value = null
  queryClient.setQueryData(key.value, result)
  mode.value = 'closed'
}
// The draft opens for checking as soon as it is written.
watch(
  () => saved.value?.status,
  (now, before) => {
    if (props.isMentor && before === 'pending' && now === 'ready' && mode.value === 'closed') {
      editSummary()
    }
  },
)

const onError = (e: unknown) => (error.value = toProblem(e).detail)
const save = useMutation({
  mutationFn: () => saveNotes(props.bookingId, notes.value.trim()),
  onSuccess: done,
  onError,
})
const share = useMutation({
  mutationFn: () =>
    shareSummary(props.bookingId, { summary: summary.value.trim(), action_items: taskList.value }),
  onSuccess: done,
  onError,
})

function submitNotes(): void {
  if (notes.value.trim().length < MIN_LENGTH) {
    error.value = `Write at least ${MIN_LENGTH} characters.`
    return
  }
  save.mutate()
}
function submitSummary(): void {
  if (!summary.value.trim()) error.value = 'Write a summary.'
  else if (taskList.value.length > MAX_TASKS) error.value = `At most ${MAX_TASKS} tasks.`
  else share.mutate()
}
</script>

<template>
  <section
    v-if="isMentor || saved || query.error.value"
    class="space-y-3 rounded-md bg-slate-50 p-3 text-sm"
    aria-label="Session notes"
    data-testid="notes-box"
  >
    <AlertMessage v-if="error ?? query.error.value">{{
      error ?? toProblem(query.error.value).detail
    }}</AlertMessage>
    <p v-if="query.isPending.value" class="text-slate-500">Loading notes…</p>

    <form v-else-if="mode === 'notes'" class="space-y-2" @submit.prevent="submitNotes">
      <TextArea
        v-model="notes"
        label="Your notes"
        :rows="4"
        hint="Only you see them. AI drafts a summary, and you check it before the mentee gets it."
      />
      <div class="flex gap-2">
        <BaseButton type="submit" :loading="save.isPending.value">Draft a summary</BaseButton>
        <BaseButton variant="secondary" @click="mode = 'closed'">Cancel</BaseButton>
      </div>
    </form>

    <form v-else-if="mode === 'summary'" class="space-y-3" @submit.prevent="submitSummary">
      <p v-if="!saved?.shared_at && saved?.summary" class="text-slate-600">
        AI wrote this draft from your notes. Check it: the mentee sees it only after you share it.
      </p>
      <TextArea v-model="summary" label="Summary" :rows="4" />
      <TextArea v-model="tasks" label="Next steps" :rows="4" hint="One per line." />
      <div class="flex flex-wrap gap-2">
        <BaseButton type="submit" :loading="share.isPending.value">{{
          saved?.shared_at ? 'Save changes' : 'Share with the mentee'
        }}</BaseButton>
        <BaseButton v-if="!saved?.shared_at" variant="secondary" @click="editNotes"
          >Back to notes</BaseButton
        >
        <BaseButton variant="secondary" @click="mode = 'closed'">Close</BaseButton>
      </div>
    </form>

    <div v-else-if="!saved" class="flex flex-wrap items-center justify-between gap-2">
      <p class="text-slate-600">Share what you discussed and what comes next.</p>
      <BaseButton variant="secondary" @click="editNotes">Add notes</BaseButton>
    </div>

    <p v-else-if="saved.status === 'pending'" role="status" class="animate-pulse text-slate-600">
      Writing a summary from your notes…
    </p>

    <div
      v-else-if="isMentor && !saved.shared_at"
      class="flex flex-wrap items-center justify-between gap-2"
    >
      <p class="text-slate-600">
        {{
          saved.status === 'failed'
            ? 'The summary could not be written. You can write it yourself.'
            : 'The summary is ready for you to check. The mentee does not see it yet.'
        }}
      </p>
      <BaseButton variant="secondary" @click="editSummary">{{
        saved.status === 'failed' ? 'Write it' : 'Check and share'
      }}</BaseButton>
    </div>

    <div v-else class="space-y-2">
      <h3 class="font-medium">Session summary</h3>
      <p class="whitespace-pre-line text-slate-700">{{ saved.summary }}</p>
      <template v-if="saved.action_items.length">
        <h4 class="font-medium">Next steps</h4>
        <ul class="list-disc space-y-1 pl-5 text-slate-700">
          <li v-for="item in saved.action_items" :key="item">{{ item }}</li>
        </ul>
      </template>
      <button
        v-if="isMentor"
        type="button"
        class="text-indigo-700 hover:underline"
        @click="editSummary"
      >
        Edit
      </button>
    </div>
  </section>
</template>
