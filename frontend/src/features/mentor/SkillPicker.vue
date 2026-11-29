<script setup lang="ts">
import { computed, useId } from 'vue'

import type { Skill } from '@/api/skills'

const props = defineProps<{ skills: Skill[]; max: number; error?: string }>()
const model = defineModel<string[]>({ required: true })
const id = useId()

const full = computed(() => model.value.length >= props.max)

function toggle(skillId: string): void {
  model.value = model.value.includes(skillId)
    ? model.value.filter((other) => other !== skillId)
    : [...model.value, skillId]
}
</script>

<template>
  <fieldset :aria-describedby="error ? `${id}-error` : undefined" class="space-y-2">
    <legend class="text-sm font-medium text-slate-700">
      Skills ({{ model.length }} of {{ max }})
    </legend>
    <p v-if="skills.length === 0" class="text-sm text-slate-500">No skills in the catalog yet.</p>
    <div class="flex flex-wrap gap-2">
      <label
        v-for="skill in skills"
        :key="skill.id"
        :class="[
          'cursor-pointer rounded-full px-3 py-1 text-sm ring-1 has-focus-visible:ring-2',
          model.includes(skill.id)
            ? 'bg-indigo-50 text-indigo-800 ring-indigo-500'
            : 'ring-slate-300 hover:bg-slate-50',
        ]"
      >
        <input
          type="checkbox"
          class="sr-only"
          :checked="model.includes(skill.id)"
          :disabled="full && !model.includes(skill.id)"
          @change="toggle(skill.id)"
        />
        {{ skill.name }}<span v-if="!skill.is_active"> (archived)</span>
      </label>
    </div>
    <p v-if="error" :id="`${id}-error`" class="text-sm text-red-700">{{ error }}</p>
  </fieldset>
</template>
