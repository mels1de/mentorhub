<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import AlertMessage from '@/components/ui/AlertMessage.vue'
import { useAuthStore } from '@/stores/auth'

// Each visitor needs one of these, so nobody downloads the other three.
const LandingView = defineAsyncComponent(() => import('./LandingView.vue'))
const dashboards = {
  mentee: defineAsyncComponent(() => import('./MenteeDashboard.vue')),
  mentor: defineAsyncComponent(() => import('./MentorDashboard.vue')),
  admin: defineAsyncComponent(() => import('./AdminDashboard.vue')),
}

const auth = useAuthStore()
const route = useRoute()

const intro = {
  mentee: 'Here is how your learning is going.',
  mentor: 'Here is how your mentoring is going.',
  admin: 'Here is how the platform is doing.',
}
const welcome = computed(() => route.query.welcome === '1')
const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 5) return 'Good night'
  if (hour < 12) return 'Good morning'
  return hour < 18 ? 'Good afternoon' : 'Good evening'
})
</script>

<template>
  <LandingView v-if="!auth.user" />
  <main v-else class="mx-auto max-w-6xl space-y-6 p-6">
    <AlertMessage v-if="welcome" tone="success">
      Welcome to MentorHub! We sent a confirmation link to {{ auth.user.email }}.
    </AlertMessage>
    <AlertMessage v-else-if="!auth.user.is_email_verified" tone="info">
      Please confirm your email address.
      <RouterLink :to="{ name: 'account' }" class="font-medium underline"
        >Resend the link</RouterLink
      >
    </AlertMessage>

    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 class="text-3xl font-semibold tracking-tight">{{ greeting }}</h1>
        <p class="mt-1 text-slate-600" data-testid="role-text">{{ intro[auth.user.role] }}</p>
      </div>
      <div v-if="auth.hasRole('mentee')" class="flex flex-wrap gap-2 text-sm font-medium">
        <RouterLink
          :to="{ name: 'ai-match' }"
          class="rounded-lg bg-white px-4 py-2.5 shadow-sm ring-1 ring-slate-300 transition hover:bg-slate-50"
          >Describe your goal to AI</RouterLink
        >
        <RouterLink
          :to="{ name: 'catalog' }"
          class="rounded-lg bg-indigo-600 px-4 py-2.5 text-white shadow-sm transition hover:bg-indigo-700"
          >Find a mentor</RouterLink
        >
      </div>
      <RouterLink
        v-else-if="auth.hasRole('mentor')"
        :to="{ name: 'mentor-profile' }"
        class="rounded-lg bg-white px-4 py-2.5 text-sm font-medium shadow-sm ring-1 ring-slate-300 transition hover:bg-slate-50"
        >Edit profile and hours</RouterLink
      >
    </header>

    <component :is="dashboards[auth.user.role]" />
  </main>
</template>
