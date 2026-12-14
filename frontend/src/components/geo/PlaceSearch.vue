<script setup lang="ts">
import { ref, useId } from 'vue'

import { searchPlaces, type Place } from '@/api/geo'
import { toProblem } from '@/api/problem'
import BaseButton from '@/components/ui/BaseButton.vue'

defineProps<{ label: string; hint?: string }>()
const emit = defineEmits<{ select: [place: Place] }>()

const id = useId()
const query = ref('')
const places = ref<Place[] | null>(null)
const error = ref<string | null>(null)
const searching = ref(false)

// On Enter or click, not on every key: the public geocoder asks for light use.
async function search(): Promise<void> {
  const q = query.value.trim()
  if (q.length < 2 || searching.value) return
  searching.value = true
  error.value = null
  places.value = null
  try {
    places.value = await searchPlaces(q)
  } catch (e) {
    error.value = toProblem(e).detail
  } finally {
    searching.value = false
  }
}

function choose(place: Place): void {
  places.value = null
  query.value = ''
  emit('select', place)
}
</script>

<template>
  <div class="relative space-y-1" @keydown.esc="places = null">
    <label :for="id" class="block text-sm font-medium text-slate-700">{{ label }}</label>
    <div class="flex gap-2">
      <!-- Not a nested form: the profile form contains this component. -->
      <input
        :id="id"
        v-model="query"
        type="search"
        maxlength="100"
        placeholder="City or district"
        class="block w-full min-w-0 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
        @keydown.enter.prevent="search"
      />
      <BaseButton variant="secondary" :loading="searching" @click="search">Find</BaseButton>
    </div>
    <p v-if="error" role="alert" class="text-sm text-red-700">{{ error }}</p>
    <p v-else-if="places && !places.length" role="status" class="text-sm text-slate-600">
      Nothing found. Check the spelling.
    </p>
    <ul
      v-else-if="places"
      class="absolute z-20 mt-1.5 w-full animate-pop-in overflow-hidden rounded-xl bg-white p-1 shadow-xl ring-1 ring-slate-200"
      data-testid="places"
    >
      <li v-for="place in places" :key="place.label">
        <button
          type="button"
          class="block w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-indigo-50 focus:bg-indigo-50"
          @click="choose(place)"
        >
          {{ place.label }}
        </button>
      </li>
    </ul>
    <p v-if="hint" class="text-sm text-slate-500">{{ hint }}</p>
  </div>
</template>
