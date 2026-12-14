<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { submitLead } from '@/api/leads'
import { fieldErrors, toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import TextArea from '@/components/ui/TextArea.vue'
import TextField from '@/components/ui/TextField.vue'
import { prepareCaptcha } from '@/lib/captcha'

const route = useRoute()
const name = ref('')
const email = ref('')
const goal = ref('')
const consent = ref(false)
const errors = ref<Record<string, string>>({})
const serverError = ref<string | null>(null)
const sending = ref(false)
const sent = ref(false)

// A failed load is retried on submit.
onMounted(() => void prepareCaptcha().catch(() => undefined))

// Campaign links (?utm_source=…) tell us which channel brought the lead.
const utm = computed(() => {
  const pick = (key: string) => {
    const value = route.query[key]
    return typeof value === 'string' && value ? value.slice(0, 100) : null
  }
  return {
    utm_source: pick('utm_source'),
    utm_medium: pick('utm_medium'),
    utm_campaign: pick('utm_campaign'),
  }
})

function validate(): boolean {
  const found: Record<string, string> = {}
  if (!name.value.trim()) found.name = 'Tell us your name.'
  if (!/^\S+@\S+\.\S+$/.test(email.value.trim())) found.email = 'Enter a valid email.'
  if (goal.value.trim().length < 10) found.goal = 'A sentence or two, at least 10 characters.'
  if (!consent.value) found.consent = 'We can only email you with your consent.'
  errors.value = found
  return Object.keys(found).length === 0
}

async function submit(): Promise<void> {
  serverError.value = null
  if (!validate()) return
  sending.value = true
  try {
    await submitLead({
      name: name.value.trim(),
      email: email.value.trim(),
      goal: goal.value.trim(),
      consent: true,
      ...utm.value,
    })
    sent.value = true
  } catch (error) {
    const problem = toProblem(error)
    if (problem.errors.length) errors.value = fieldErrors(problem)
    else serverError.value = problem.detail
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <main class="mx-auto max-w-xl space-y-6 p-6">
    <header class="space-y-2">
      <h1 class="text-3xl font-semibold">Get matched with a mentor</h1>
      <p class="text-slate-600">
        Tell us what you want to learn. We'll email you mentors who fit, no account needed.
      </p>
    </header>

    <AlertMessage v-if="sent" tone="success" data-testid="sent">
      Thanks! Check your inbox: the first suggestions are on their way.
      <RouterLink :to="{ name: 'catalog' }" class="font-medium underline"
        >Browse mentors now</RouterLink
      >
    </AlertMessage>

    <form
      v-else
      class="space-y-4 rounded-lg bg-white p-5 shadow-sm ring-1 ring-slate-200"
      novalidate
      @submit.prevent="submit"
    >
      <AlertMessage v-if="serverError">{{ serverError }}</AlertMessage>
      <TextField v-model="name" label="Your name" autocomplete="name" :error="errors.name" />
      <TextField
        v-model="email"
        label="Email"
        type="email"
        autocomplete="email"
        :error="errors.email"
      />
      <TextArea v-model="goal" label="What do you want to learn or achieve?" :error="errors.goal" />
      <div class="space-y-1">
        <label class="flex items-start gap-2 text-sm">
          <input v-model="consent" type="checkbox" class="mt-1" data-testid="consent" />
          <span>
            I agree that MentorHub emails me up to three messages with mentor suggestions. I can
            unsubscribe at any time with the link in every email.
          </span>
        </label>
        <p v-if="errors.consent" class="text-sm text-red-700">{{ errors.consent }}</p>
      </div>
      <BaseButton type="submit" :loading="sending">Send me mentor suggestions</BaseButton>
    </form>
  </main>
</template>
