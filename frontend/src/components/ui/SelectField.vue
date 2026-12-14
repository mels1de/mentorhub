<script setup lang="ts" generic="T extends string">
import { useId } from 'vue'

import SelectMenu from './SelectMenu.vue'

defineProps<{
  label: string
  options: readonly { value: T; label: string }[]
  error?: string
}>()

const model = defineModel<T>({ required: true })
const id = useId()
</script>

<template>
  <div class="space-y-1">
    <label :for="id" class="block text-sm font-medium text-slate-700">{{ label }}</label>
    <SelectMenu
      :id="id"
      v-model="model"
      :options="options"
      :invalid="Boolean(error)"
      :describedby="error ? `${id}-error` : undefined"
      class="w-full"
    />
    <p v-if="error" :id="`${id}-error`" class="text-sm text-red-700">{{ error }}</p>
  </div>
</template>
