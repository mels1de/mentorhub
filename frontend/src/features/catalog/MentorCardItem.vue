<script setup lang="ts">
import { RouterLink } from 'vue-router'

import type { MentorCard } from '@/api/mentors'
import MentorAvatar from '@/components/mentor/MentorAvatar.vue'
import RatingBadge from '@/components/mentor/RatingBadge.vue'

defineProps<{ mentor: MentorCard }>()
</script>

<template>
  <article
    class="flex gap-4 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200 transition duration-200 hover:-translate-y-0.5 hover:shadow-md hover:ring-indigo-300"
    data-testid="mentor-card"
  >
    <MentorAvatar :name="mentor.display_name" :url="mentor.avatar_url" />
    <div class="min-w-0 flex-1 space-y-1">
      <div class="flex flex-wrap items-baseline justify-between gap-2">
        <RouterLink
          :to="{ name: 'mentor', params: { id: mentor.id } }"
          class="text-lg font-semibold text-slate-900 hover:text-indigo-700"
        >
          {{ mentor.display_name }}
        </RouterLink>
        <span class="font-medium"
          >${{ mentor.hourly_rate }}<span class="text-slate-500">/h</span></span
        >
      </div>
      <p class="text-slate-700">{{ mentor.headline }}</p>
      <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
        <RatingBadge :rating="mentor.rating_avg" :count="mentor.reviews_count" />
        <span class="text-sm text-slate-500"
          >{{ mentor.years_of_experience }} years of experience</span
        >
        <span class="text-sm text-slate-500" data-testid="where">
          {{ mentor.city ? [mentor.city, mentor.country].filter(Boolean).join(', ') : 'Online' }}
          <template v-if="mentor.distance_km != null"> · {{ mentor.distance_km }} km away</template>
        </span>
      </div>
      <ul class="flex flex-wrap gap-1.5 pt-1">
        <li
          v-for="skill in mentor.skills"
          :key="skill.id"
          class="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs text-slate-700"
        >
          {{ skill.name }}
        </li>
      </ul>
    </div>
  </article>
</template>
