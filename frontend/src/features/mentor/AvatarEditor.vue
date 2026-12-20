<script setup lang="ts">
import { ref, useId } from 'vue'

import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'

import { AVATAR_TYPES, avatarProblem } from './profileForm'

const props = defineProps<{
  url: string | null
  upload: (file: File) => Promise<unknown>
  remove: () => Promise<unknown>
}>()

const id = useId()
const error = ref<string | null>(null)
const busy = ref(false)

async function run(action: () => Promise<unknown>): Promise<void> {
  error.value = null
  busy.value = true
  try {
    await action()
  } catch (err) {
    error.value = toProblem(err).detail
  } finally {
    busy.value = false
  }
}

async function choose(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  error.value = avatarProblem(file)
  if (!error.value) await run(() => props.upload(file))
  // Otherwise choosing the same file again fires no change event.
  input.value = ''
}
</script>

<template>
  <section class="space-y-3 rounded-lg bg-white p-5 shadow-sm ring-1 ring-slate-200">
    <h2 class="font-medium">Photo</h2>
    <AlertMessage v-if="error">{{ error }}</AlertMessage>
    <div class="flex items-center gap-4">
      <img v-if="url" :src="url" alt="Your photo" class="size-20 rounded-full object-cover" />
      <div v-else class="size-20 rounded-full bg-slate-100" aria-hidden="true" />
      <div class="space-y-2">
        <p :id="`${id}-hint`" class="text-sm text-slate-600">JPEG, PNG or WebP, up to 2 MB</p>
        <div class="flex flex-wrap items-center gap-2">
          <!-- The native file input can't be styled and its text overflows narrow screens:
               it is hidden visually and its label works as the button. -->
          <input
            :id="id"
            type="file"
            :accept="AVATAR_TYPES.join(',')"
            :disabled="busy"
            :aria-describedby="`${id}-hint`"
            class="peer sr-only"
            @change="choose"
          />
          <label
            :for="id"
            class="inline-flex cursor-pointer items-center rounded-lg bg-white px-4 py-2 text-sm font-medium text-slate-700 shadow-sm ring-1 ring-slate-300 transition peer-focus-visible:ring-2 peer-focus-visible:ring-indigo-500 peer-disabled:cursor-not-allowed peer-disabled:opacity-60 hover:bg-slate-50"
            >{{ url ? 'Change photo' : 'Upload photo' }}</label
          >
          <p v-if="busy" role="status" class="text-sm text-slate-600">Working…</p>
          <BaseButton v-else-if="url" variant="secondary" @click="run(props.remove)"
            >Remove photo</BaseButton
          >
        </div>
      </div>
    </div>
  </section>
</template>
