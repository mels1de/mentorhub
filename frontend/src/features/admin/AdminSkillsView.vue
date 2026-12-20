<script setup lang="ts">
import { computed, onScopeDispose, ref, watch } from 'vue'

import { toProblem } from '@/api/problem'
import type { Skill, SkillCategory, SkillFilters } from '@/api/skills'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import SelectField from '@/components/ui/SelectField.vue'
import TextField from '@/components/ui/TextField.vue'

import SkillForm from './SkillForm.vue'
import { CATEGORY_LABELS, CATEGORY_OPTIONS } from './skillForm'
import { SKILLS_PAGE_SIZE, useSkillMutations, useSkillsPage } from './useSkills'

const SEARCH_DELAY_MS = 300
const categoryFilterOptions = [{ value: '' as const, label: 'All categories' }, ...CATEGORY_OPTIONS]

const page = ref(1)
const search = ref('')
const debouncedSearch = ref('')
const category = ref<SkillCategory | ''>('')
const showArchived = ref(false)

let timer: ReturnType<typeof setTimeout> | undefined
watch(search, (value) => {
  clearTimeout(timer)
  timer = setTimeout(() => (debouncedSearch.value = value.trim()), SEARCH_DELAY_MS)
})
onScopeDispose(() => clearTimeout(timer))
watch([debouncedSearch, category, showArchived], () => (page.value = 1), { flush: 'sync' })

const filters = computed<SkillFilters>(() => ({
  page: page.value,
  size: SKILLS_PAGE_SIZE,
  q: debouncedSearch.value || undefined,
  category: category.value || undefined,
  include_archived: showArchived.value || undefined,
}))
const { data, isPending, isError, error, isPlaceholderData } = useSkillsPage(filters)

// Archiving the last row of the last page leaves us past the end.
watch(data, (value) => {
  if (value && !isPlaceholderData.value && page.value > Math.max(value.pages, 1)) {
    page.value = Math.max(value.pages, 1)
  }
})

const { update, archive } = useSkillMutations()
const editing = ref<Skill | 'new' | null>(null)
const actionError = ref<string | null>(null)
const busyId = ref<string | null>(null)

async function toggleArchived(skill: Skill): Promise<void> {
  actionError.value = null
  busyId.value = skill.id
  try {
    if (skill.is_active) await archive.mutateAsync(skill.id)
    else await update.mutateAsync({ id: skill.id, body: { is_active: true } })
  } catch (err) {
    actionError.value = toProblem(err).detail
  } finally {
    busyId.value = null
  }
}
</script>

<template>
  <main class="mx-auto max-w-4xl space-y-4 p-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-semibold">Skills</h1>
      <BaseButton @click="editing = 'new'">Add skill</BaseButton>
    </div>

    <SkillForm
      v-if="editing"
      :key="editing === 'new' ? 'new' : editing.id"
      :skill="editing === 'new' ? undefined : editing"
      @saved="editing = null"
      @cancel="editing = null"
    />

    <div class="grid items-end gap-4 sm:grid-cols-3">
      <TextField v-model="search" label="Search" />
      <SelectField v-model="category" label="Filter by category" :options="categoryFilterOptions" />
      <label class="flex items-center gap-2 py-2 text-sm">
        <input v-model="showArchived" type="checkbox" /> Show archived
      </label>
    </div>

    <AlertMessage v-if="actionError">{{ actionError }}</AlertMessage>
    <p v-if="isPending" role="status" class="text-slate-600">Loading…</p>
    <AlertMessage v-else-if="isError">{{ toProblem(error).detail }}</AlertMessage>
    <p v-else-if="data && data.total === 0" class="text-slate-600">No skills found.</p>

    <template v-else-if="data">
      <div class="overflow-x-auto rounded-lg">
        <table
          :class="[
            'w-full overflow-hidden rounded-lg bg-white text-sm shadow-sm ring-1 ring-slate-200',
            isPlaceholderData && 'opacity-60',
          ]"
        >
          <thead class="bg-slate-50 text-left text-slate-500">
            <tr>
              <th class="px-4 py-2">Name</th>
              <th class="px-4 py-2">Category</th>
              <th class="px-4 py-2">Status</th>
              <th class="px-4 py-2"><span class="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="skill in data.items" :key="skill.id" data-testid="skill-row">
              <td class="px-4 py-2">{{ skill.name }}</td>
              <td class="px-4 py-2">{{ CATEGORY_LABELS[skill.category] }}</td>
              <td class="px-4 py-2">{{ skill.is_active ? 'Active' : 'Archived' }}</td>
              <td class="space-x-2 px-4 py-2 text-right">
                <BaseButton
                  variant="secondary"
                  :aria-label="`Edit ${skill.name}`"
                  @click="editing = skill"
                  >Edit</BaseButton
                >
                <BaseButton
                  variant="secondary"
                  :loading="busyId === skill.id"
                  :disabled="busyId !== null"
                  :aria-label="`${skill.is_active ? 'Archive' : 'Restore'} ${skill.name}`"
                  @click="toggleArchived(skill)"
                  >{{ skill.is_active ? 'Archive' : 'Restore' }}</BaseButton
                >
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <nav class="flex items-center justify-between text-sm" aria-label="Pagination">
        <span>Page {{ data.page }} of {{ Math.max(data.pages, 1) }} · {{ data.total }} skills</span>
        <div class="flex gap-2">
          <BaseButton variant="secondary" :disabled="page <= 1" @click="page--"
            >Previous</BaseButton
          >
          <BaseButton variant="secondary" :disabled="page >= data.pages" @click="page++"
            >Next</BaseButton
          >
        </div>
      </nav>
    </template>
  </main>
</template>
