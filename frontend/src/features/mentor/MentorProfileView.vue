<script setup lang="ts">
import { computed, ref } from 'vue'

import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { useAuthStore } from '@/stores/auth'

import AvatarEditor from './AvatarEditor.vue'
import ProfileForm from './ProfileForm.vue'
import { useAllSkills, useOwnMentor } from './useOwnMentor'

const auth = useAuthStore()
const { profile, save, publish, upload, remove } = useOwnMentor()
const skills = useAllSkills()

const mentor = computed(() => profile.data.value ?? null)
const loadError = computed(() => profile.error.value ?? skills.error.value)
const loading = computed(() => profile.isPending.value || skills.isPending.value)
const message = ref<{ tone: 'success' | 'error'; text: string } | null>(null)

async function togglePublished(): Promise<void> {
  if (!mentor.value) return
  try {
    const { is_published } = await publish.mutateAsync(!mentor.value.is_published)
    message.value = {
      tone: 'success',
      text: is_published ? 'Your profile is public.' : 'Your profile is hidden.',
    }
  } catch (error) {
    message.value = { tone: 'error', text: toProblem(error).detail }
  }
}
</script>

<template>
  <main class="mx-auto max-w-2xl space-y-6 p-6">
    <h1 class="text-2xl font-semibold">Mentor profile</h1>
    <AlertMessage v-if="message" :tone="message.tone">{{ message.text }}</AlertMessage>

    <AlertMessage v-if="loadError">{{ toProblem(loadError).detail }}</AlertMessage>
    <p v-else-if="loading" role="status" class="text-slate-600">Loading…</p>

    <template v-else>
      <section
        v-if="mentor"
        class="flex items-center justify-between rounded-lg bg-white p-5 shadow-sm ring-1 ring-slate-200"
      >
        <div>
          <p class="font-medium" data-testid="publish-status">
            {{ mentor.is_published ? 'Public' : 'Draft' }}
          </p>
          <p class="text-sm text-slate-600">
            {{
              mentor.is_published
                ? 'Mentees can see your profile.'
                : auth.user?.is_email_verified
                  ? 'Only you can see it.'
                  : 'Confirm your email to publish it.'
            }}
          </p>
        </div>
        <BaseButton
          :variant="mentor.is_published ? 'secondary' : 'primary'"
          :loading="publish.isPending.value"
          :disabled="!mentor.is_published && !auth.user?.is_email_verified"
          @click="togglePublished"
        >
          {{ mentor.is_published ? 'Hide' : 'Publish' }}
        </BaseButton>
      </section>
      <AlertMessage v-else tone="info">
        Save your profile first; then you can add a photo and publish it.
      </AlertMessage>

      <AvatarEditor
        v-if="mentor"
        :url="mentor.avatar_url ?? null"
        :upload="upload.mutateAsync"
        :remove="() => remove.mutateAsync()"
      />
      <ProfileForm
        :profile="mentor"
        :skills="skills.data.value ?? []"
        :save="save.mutateAsync"
        @saved="message = { tone: 'success', text: 'Profile saved.' }"
      />
    </template>
  </main>
</template>
