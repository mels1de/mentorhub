<script setup lang="ts">
import { computed, ref } from 'vue'

import type { Skill } from '@/api/skills'

import { RATINGS, type CatalogFilters } from './catalogQuery'

const props = defineProps<{ filters: CatalogFilters; skills: Skill[] }>()
const emit = defineEmits<{ change: [patch: Partial<CatalogFilters>] }>()

const skillSearch = ref('')
const visibleSkills = computed(() => {
  const needle = skillSearch.value.trim().toLowerCase()
  const chosen = new Set(props.filters.skills)
  return props.skills
    .filter((s) => chosen.has(s.id) || !needle || s.name.toLowerCase().includes(needle))
    .sort(
      (a, b) => Number(chosen.has(b.id)) - Number(chosen.has(a.id)) || a.name.localeCompare(b.name),
    )
})

function toggleSkill(id: string, on: boolean): void {
  const skills = on ? [...props.filters.skills, id] : props.filters.skills.filter((s) => s !== id)
  emit('change', { skills })
}

function price(field: 'minPrice' | 'maxPrice', value: string): void {
  emit('change', { [field]: /^\d{1,6}(\.\d{1,2})?$/.test(value.trim()) ? value.trim() : '' })
}

const input = 'block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm'
</script>

<template>
  <aside class="space-y-6" aria-label="Filters">
    <section class="space-y-2">
      <h2 class="text-sm font-semibold text-slate-700">Skills</h2>
      <input v-model="skillSearch" type="search" placeholder="Filter skills" :class="input" />
      <ul class="max-h-64 space-y-1 overflow-y-auto pr-1" data-testid="skill-options">
        <li v-for="skill in visibleSkills" :key="skill.id">
          <label class="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              :checked="filters.skills.includes(skill.id)"
              @change="toggleSkill(skill.id, ($event.target as HTMLInputElement).checked)"
            />
            {{ skill.name }}
          </label>
        </li>
      </ul>
      <fieldset v-if="filters.skills.length > 1" class="flex gap-4 text-sm">
        <legend class="sr-only">How to match skills</legend>
        <label class="flex items-center gap-1">
          <input
            type="radio"
            :checked="filters.mode === 'any'"
            @change="emit('change', { mode: 'any' })"
          />
          Any of them
        </label>
        <label class="flex items-center gap-1">
          <input
            type="radio"
            :checked="filters.mode === 'all'"
            @change="emit('change', { mode: 'all' })"
          />
          All of them
        </label>
      </fieldset>
    </section>

    <section class="space-y-2">
      <h2 class="text-sm font-semibold text-slate-700">Price per hour, USD</h2>
      <div class="flex items-center gap-2">
        <input
          :value="filters.minPrice"
          inputmode="decimal"
          placeholder="From"
          aria-label="Minimum price"
          :class="input"
          @change="price('minPrice', ($event.target as HTMLInputElement).value)"
        />
        <span aria-hidden="true">–</span>
        <input
          :value="filters.maxPrice"
          inputmode="decimal"
          placeholder="To"
          aria-label="Maximum price"
          :class="input"
          @change="price('maxPrice', ($event.target as HTMLInputElement).value)"
        />
      </div>
    </section>

    <section class="space-y-2">
      <h2 class="text-sm font-semibold text-slate-700">Rating</h2>
      <select
        :value="filters.minRating"
        aria-label="Minimum rating"
        :class="input"
        @change="emit('change', { minRating: ($event.target as HTMLSelectElement).value })"
      >
        <option v-for="r in RATINGS" :key="r.value" :value="r.value">{{ r.label }}</option>
      </select>
    </section>
  </aside>
</template>
