<script setup lang="ts">
import { useQueryClient } from '@tanstack/vue-query'
import { RouterLink, useRouter } from 'vue-router'

import { DevHeaderLinks } from '@/components/dev'
import NotificationBell from '@/features/notifications/NotificationBell.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const queryClient = useQueryClient()

async function logout(): Promise<void> {
  await auth.logout()
  // Cached responses belong to the previous user.
  queryClient.clear()
  await router.replace({ name: 'login' })
}
</script>

<template>
  <header class="border-b border-slate-200 bg-white">
    <nav class="mx-auto flex max-w-5xl items-center gap-6 px-6 py-3 text-sm">
      <RouterLink :to="{ name: 'home' }" class="font-semibold text-indigo-700"
        >MentorHub</RouterLink
      >
      <RouterLink :to="{ name: 'catalog' }" class="hover:underline">Find a mentor</RouterLink>
      <component :is="DevHeaderLinks" v-if="DevHeaderLinks" />
      <template v-if="auth.isAuthenticated">
        <RouterLink :to="{ name: 'ai-match' }" class="hover:underline">AI match</RouterLink>
        <RouterLink :to="{ name: 'assistant' }" class="hover:underline">Assistant</RouterLink>
        <RouterLink
          v-if="auth.hasRole('mentee', 'mentor')"
          :to="{ name: 'bookings' }"
          class="hover:underline"
        >
          My bookings
        </RouterLink>
        <RouterLink :to="{ name: 'account' }" class="hover:underline">Account</RouterLink>
        <RouterLink
          v-if="auth.hasRole('mentor')"
          :to="{ name: 'mentor-profile' }"
          class="hover:underline"
        >
          Mentor profile
        </RouterLink>
        <RouterLink
          v-if="auth.hasRole('admin')"
          :to="{ name: 'admin-users' }"
          class="hover:underline"
        >
          Users
        </RouterLink>
        <RouterLink
          v-if="auth.hasRole('admin')"
          :to="{ name: 'admin-skills' }"
          class="hover:underline"
        >
          Skills
        </RouterLink>
        <RouterLink
          v-if="auth.hasRole('admin')"
          :to="{ name: 'admin-leads' }"
          class="hover:underline"
        >
          Leads
        </RouterLink>
        <span class="ml-auto"><NotificationBell /></span>
        <span class="text-slate-500">{{ auth.user?.email }}</span>
        <button type="button" class="text-slate-700 hover:underline" @click="logout">
          Log out
        </button>
      </template>
      <template v-else>
        <RouterLink :to="{ name: 'get-matched' }" class="ml-auto hover:underline"
          >Get matched</RouterLink
        >
        <RouterLink :to="{ name: 'login' }" class="hover:underline">Log in</RouterLink>
        <RouterLink :to="{ name: 'register' }" class="hover:underline">Sign up</RouterLink>
      </template>
    </nav>
  </header>
</template>
