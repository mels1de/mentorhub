<script setup lang="ts">
import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/vue-query'
import { computed, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { fetchPlans, requestPlan, type PlanRequest } from '@/api/ai'
import { fieldErrors, toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import SelectField from '@/components/ui/SelectField.vue'
import TextArea from '@/components/ui/TextArea.vue'
import TextField from '@/components/ui/TextField.vue'
import { useAuthStore } from '@/stores/auth'

import { LEVELS, levelLabel, plansKey, POLL_MS, progress } from './plans'

const auth = useAuthStore()
const router = useRouter()
const queryClient = useQueryClient()

const goal = ref('')
const level = ref<NonNullable<PlanRequest['level']>>('beginner')
const hours = ref('5')
const errors = ref<Record<string, string>>({})
const problem = ref<string | null>(null)

const list = useInfiniteQuery({
  queryKey: computed(() => plansKey(auth.user?.id)),
  queryFn: ({ pageParam }) => fetchPlans(pageParam),
  initialPageParam: undefined as string | undefined,
  getNextPageParam: (last) => last.next_cursor ?? undefined,
  refetchInterval: (query) =>
    query.state.data?.pages.some((p) => p.items.some((i) => i.status === 'pending'))
      ? POLL_MS
      : false,
})
const plans = computed(() => list.data.value?.pages.flatMap((p) => p.items) ?? [])

const create = useMutation({
  mutationFn: requestPlan,
  onSuccess: (plan) => {
    void queryClient.invalidateQueries({ queryKey: plansKey(auth.user?.id) })
    void router.push({ name: 'plan', params: { id: plan.id } })
  },
  onError: (error) => {
    const found = toProblem(error)
    if (found.errors.length) errors.value = fieldErrors(found)
    else problem.value = found.detail
  },
})

function submit(): void {
  const found: Record<string, string> = {}
  const perWeek = Number(hours.value)
  if (goal.value.trim().length < 10) found.goal = 'A sentence or two, at least 10 characters.'
  if (!Number.isInteger(perWeek) || perWeek < 1 || perWeek > 40) {
    found.hours_per_week = 'A whole number from 1 to 40.'
  }
  errors.value = found
  problem.value = null
  if (Object.keys(found).length) return
  create.mutate({ goal: goal.value.trim(), level: level.value, hours_per_week: perWeek })
}
</script>

<template>
  <main class="mx-auto max-w-3xl space-y-8 p-6">
    <header class="space-y-2">
      <h1 class="text-3xl font-semibold">Learning plan</h1>
      <p class="text-slate-600">
        Tell us your goal in any language and get a plan for eight weeks, with tasks you can tick
        off.
      </p>
    </header>

    <form
      class="space-y-4 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200"
      novalidate
      @submit.prevent="submit"
    >
      <TextArea
        v-model="goal"
        label="What do you want to be able to do?"
        :rows="3"
        :error="errors.goal"
      />
      <div class="grid gap-4 sm:grid-cols-2">
        <SelectField v-model="level" label="Where you are now" :options="LEVELS" />
        <TextField
          v-model="hours"
          label="Hours a week"
          inputmode="numeric"
          :error="errors.hours_per_week"
        />
      </div>
      <AlertMessage v-if="problem">{{ problem }}</AlertMessage>
      <BaseButton type="submit" :loading="create.isPending.value">Make my plan</BaseButton>
    </form>

    <section class="space-y-3">
      <h2 class="text-lg font-semibold">Your plans</h2>
      <AlertMessage v-if="list.error.value">{{ toProblem(list.error.value).detail }}</AlertMessage>
      <p v-else-if="list.isPending.value" role="status" class="text-slate-600">Loading…</p>
      <p v-else-if="!plans.length" class="text-slate-600" data-testid="empty">
        No plans yet. The first one will be kept here.
      </p>
      <RouterLink
        v-for="(plan, index) in plans"
        :key="plan.id"
        :to="{ name: 'plan', params: { id: plan.id } }"
        class="stagger block rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200 transition hover:-translate-y-0.5 hover:shadow-md hover:ring-indigo-300"
        :style="{ '--i': index }"
        data-testid="plan"
      >
        <span class="line-clamp-2 font-medium">{{ plan.goal }}</span>
        <span class="mt-1 block text-sm text-slate-600">
          <template v-if="plan.status === 'ready'">
            {{ levelLabel(plan.level) }}, {{ plan.hours_per_week }} h a week · {{ progress(plan) }}%
            done
          </template>
          <template v-else-if="plan.status === 'pending'">Being written…</template>
          <template v-else>Could not be written</template>
        </span>
      </RouterLink>
      <BaseButton
        v-if="list.hasNextPage.value"
        variant="secondary"
        :loading="list.isFetchingNextPage.value"
        @click="list.fetchNextPage()"
        >Show older</BaseButton
      >
    </section>
  </main>
</template>
