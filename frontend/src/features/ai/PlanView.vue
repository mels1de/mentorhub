<script setup lang="ts">
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { deletePlan, fetchPlan, updateWeek } from '@/api/ai'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { useAuthStore } from '@/stores/auth'

import { levelLabel, plansKey, POLL_MS, progress } from './plans'
import { usePageTitle } from '@/lib/usePageTitle'

const props = defineProps<{ id: string }>()

const auth = useAuthStore()
const router = useRouter()
const queryClient = useQueryClient()
const problem = ref<string | null>(null)

const key = computed(() => [...plansKey(auth.user?.id), props.id])
const query = useQuery({
  queryKey: key,
  queryFn: () => fetchPlan(props.id),
  refetchInterval: (q) => (q.state.data?.status === 'pending' ? POLL_MS : false),
  retry: (count, error) => toProblem(error).status !== 404 && count < 2,
})
const plan = computed(() => query.data.value)
usePageTitle(() => plan.value?.goal)

const week = useMutation({
  mutationFn: ({ number, done }: { number: number; done: boolean }) =>
    updateWeek(props.id, number, done),
  onSuccess: (saved) => {
    problem.value = null
    queryClient.setQueryData(key.value, saved)
    void queryClient.invalidateQueries({ queryKey: plansKey(auth.user?.id), exact: true })
  },
  onError: (error) => (problem.value = toProblem(error).detail),
})
const isDone = (number: number) => plan.value?.done_weeks.includes(number) ?? false

const remove = useMutation({
  mutationFn: () => deletePlan(props.id),
  onSuccess: async () => {
    await router.replace({ name: 'plans' })
    queryClient.removeQueries({ queryKey: key.value })
    void queryClient.invalidateQueries({ queryKey: plansKey(auth.user?.id) })
  },
  onError: (error) => (problem.value = toProblem(error).detail),
})
const confirming = ref(false)
</script>

<template>
  <main class="mx-auto max-w-3xl space-y-6 p-6">
    <RouterLink :to="{ name: 'plans' }" class="text-sm text-indigo-700 hover:underline"
      >← All plans</RouterLink
    >
    <AlertMessage v-if="query.error.value">{{ toProblem(query.error.value).detail }}</AlertMessage>
    <p v-else-if="!plan" role="status" class="text-slate-600">Loading…</p>
    <template v-else>
      <header class="space-y-1">
        <h1 class="text-2xl font-semibold text-balance">{{ plan.goal }}</h1>
        <p class="text-slate-600">
          {{ levelLabel(plan.level) }}, {{ plan.hours_per_week }} hours a week
        </p>
      </header>
      <AlertMessage v-if="problem">{{ problem }}</AlertMessage>

      <div
        v-if="plan.status === 'pending'"
        role="status"
        class="space-y-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200"
      >
        <p class="font-medium">Writing your plan. This can take a minute.</p>
        <p class="text-sm text-slate-600">
          You can leave this page: we will send a notification when it is ready.
        </p>
        <div class="space-y-3" aria-hidden="true">
          <div v-for="n in 4" :key="n" class="h-12 animate-pulse rounded-xl bg-slate-100" />
        </div>
      </div>
      <AlertMessage v-else-if="plan.status === 'failed'">
        We could not write this plan.
        <RouterLink :to="{ name: 'plans' }" class="font-medium underline">Try again</RouterLink>
      </AlertMessage>

      <template v-else>
        <div class="space-y-2">
          <div class="flex justify-between text-sm text-slate-600">
            <span>{{ plan.done_weeks.length }} of 8 weeks done</span>
            <span>{{ progress(plan) }}%</span>
          </div>
          <div
            role="progressbar"
            aria-label="Progress"
            :aria-valuenow="progress(plan)"
            aria-valuemin="0"
            aria-valuemax="100"
            class="h-2 overflow-hidden rounded-full bg-indigo-100"
          >
            <div
              class="h-full rounded-full bg-indigo-600 transition-[width] duration-500"
              :style="{ width: `${progress(plan)}%` }"
            />
          </div>
        </div>

        <ol class="space-y-4">
          <li
            v-for="(item, index) in plan.weeks"
            :key="index"
            :class="[
              'stagger rounded-2xl bg-white p-5 shadow-sm ring-1 transition',
              isDone(index + 1) ? 'ring-emerald-300' : 'ring-slate-200',
            ]"
            :style="{ '--i': index }"
            data-testid="week"
          >
            <div class="flex items-start justify-between gap-4">
              <div>
                <p class="text-sm text-slate-500">Week {{ index + 1 }}</p>
                <h2 class="text-lg font-semibold">{{ item.topic }}</h2>
              </div>
              <label class="flex shrink-0 cursor-pointer items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  class="size-5"
                  :checked="isDone(index + 1)"
                  :disabled="week.isPending.value"
                  @change="
                    week.mutate({
                      number: index + 1,
                      done: ($event.target as HTMLInputElement).checked,
                    })
                  "
                />
                Done
              </label>
            </div>
            <ul class="mt-3 list-disc space-y-1 pl-5 text-slate-700">
              <li v-for="task in item.tasks" :key="task">{{ task }}</li>
            </ul>
            <p class="mt-3 rounded-xl bg-slate-50 px-4 py-2 text-sm text-slate-700">
              <span class="font-medium">By the end:</span> {{ item.result }}
            </p>
          </li>
        </ol>

        <div class="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-indigo-50 p-5">
          <p class="text-slate-800">A mentor can check the plan and help when you get stuck.</p>
          <RouterLink
            :to="{ name: 'ai-match', state: { goal: plan.goal } }"
            class="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-indigo-700"
            >Find mentors for this goal</RouterLink
          >
        </div>
        <p class="text-sm text-slate-500">
          This plan is written by AI and can be wrong. Change the order or the pace as you need.
        </p>
      </template>

      <BaseButton
        v-if="plan.status !== 'pending'"
        :variant="confirming ? 'danger' : 'secondary'"
        :loading="remove.isPending.value"
        @click="confirming ? remove.mutate() : (confirming = true)"
        >{{ confirming ? 'Yes, delete this plan' : 'Delete plan' }}</BaseButton
      >
    </template>
  </main>
</template>
