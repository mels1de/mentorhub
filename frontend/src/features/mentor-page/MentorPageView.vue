<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import { fetchMentor } from '@/api/mentors'
import { toProblem } from '@/api/problem'
import MentorAvatar from '@/components/mentor/MentorAvatar.vue'
import RatingBadge from '@/components/mentor/RatingBadge.vue'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BookingPanel from '@/features/bookings/BookingPanel.vue'
import MessageButton from '@/features/chat/MessageButton.vue'
import { useAuthStore } from '@/stores/auth'

import MentorReviews from './MentorReviews.vue'
import { usePageTitle } from '@/lib/usePageTitle'

const props = defineProps<{ id: string }>()
const auth = useAuthStore()

const mentor = useQuery({
  queryKey: computed(() => ['mentors', props.id]),
  queryFn: () => fetchMentor(props.id),
  retry: (count, error) => toProblem(error).status !== 404 && count < 2,
})
const notFound = computed(() => mentor.error.value && toProblem(mentor.error.value).status === 404)
usePageTitle(() => mentor.data.value?.display_name)
</script>

<template>
  <main class="mx-auto max-w-4xl space-y-8 p-6">
    <RouterLink :to="{ name: 'catalog' }" class="text-sm text-indigo-700 hover:underline">
      ← All mentors
    </RouterLink>

    <div
      v-if="notFound"
      class="rounded-lg border border-dashed border-slate-300 p-8 text-center"
      data-testid="not-found"
    >
      This mentor doesn't exist or has hidden their profile.
    </div>
    <AlertMessage v-else-if="mentor.error.value">{{
      toProblem(mentor.error.value).detail
    }}</AlertMessage>
    <p v-else-if="mentor.isPending.value" role="status" class="text-slate-600">Loading…</p>

    <template v-else-if="mentor.data.value">
      <header class="flex flex-col gap-6 sm:flex-row sm:items-center">
        <MentorAvatar
          :name="mentor.data.value.display_name"
          :url="mentor.data.value.avatar_url"
          size="lg"
        />
        <div class="flex-1 space-y-2">
          <h1 class="text-3xl font-semibold">{{ mentor.data.value.display_name }}</h1>
          <p class="text-lg text-slate-700">{{ mentor.data.value.headline }}</p>
          <div class="flex flex-wrap items-center gap-x-5 gap-y-1">
            <RatingBadge
              :rating="mentor.data.value.rating_avg"
              :count="mentor.data.value.reviews_count"
            />
            <span class="font-medium">${{ mentor.data.value.hourly_rate }} / hour</span>
            <span class="text-sm text-slate-500"
              >{{ mentor.data.value.years_of_experience }} years of experience</span
            >
            <span class="text-sm text-slate-500">{{
              mentor.data.value.city
                ? [mentor.data.value.city, mentor.data.value.country].filter(Boolean).join(', ')
                : 'Online'
            }}</span>
          </div>
        </div>
        <MessageButton
          v-if="auth.hasRole('mentee')"
          :target="{ mentor_id: mentor.data.value.id }"
          label="Message"
          class="sm:self-start"
        />
      </header>

      <ul class="flex flex-wrap gap-2">
        <li
          v-for="skill in mentor.data.value.skills"
          :key="skill.id"
          class="rounded-full bg-indigo-50 px-3 py-1 text-sm text-indigo-800"
        >
          {{ skill.name }}
        </li>
      </ul>

      <section class="space-y-2">
        <h2 class="text-lg font-semibold">About</h2>
        <p class="whitespace-pre-line text-slate-700" data-testid="bio">
          {{ mentor.data.value.bio }}
        </p>
      </section>

      <BookingPanel :mentor="mentor.data.value" />

      <MentorReviews :mentor-id="id" :count="mentor.data.value.reviews_count" />
    </template>
  </main>
</template>
