<script setup lang="ts">
import { ref } from 'vue'

import type { Place } from '@/api/geo'
import PlaceSearch from '@/components/geo/PlaceSearch.vue'
import BaseButton from '@/components/ui/BaseButton.vue'

import { RADII, roundPoint, type CatalogFilters } from './catalogQuery'

defineProps<{ filters: CatalogFilters }>()
const emit = defineEmits<{ change: [patch: Partial<CatalogFilters>] }>()

const locating = ref(false)
const error = ref<string | null>(null)

function goTo(lat: number, lng: number, place: string): void {
  error.value = null
  emit('change', { near: roundPoint({ lat, lng }), place, bbox: null, sort: '' })
}

function nearMe(): void {
  if (!navigator.geolocation) {
    error.value = 'Your browser cannot share a location. Search for your city instead.'
    return
  }
  locating.value = true
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      locating.value = false
      goTo(coords.latitude, coords.longitude, 'you')
    },
    (failure) => {
      locating.value = false
      error.value =
        failure.code === failure.PERMISSION_DENIED
          ? 'Location access is blocked. Search for your city instead.'
          : 'We could not find your location. Search for your city instead.'
    },
    { timeout: 10_000, maximumAge: 5 * 60_000 },
  )
}

const onPlace = (place: Place) => goTo(place.lat, place.lng, place.city)
</script>

<template>
  <section class="space-y-2" aria-label="Location">
    <div class="flex flex-wrap items-end gap-2">
      <PlaceSearch label="Near" class="w-full sm:w-80" @select="onPlace" />
      <BaseButton variant="secondary" :loading="locating" @click="nearMe">Near me</BaseButton>
      <BaseButton
        variant="secondary"
        data-testid="toggle-map"
        @click="emit('change', { view: filters.view === 'map' ? 'list' : 'map' })"
      >
        {{ filters.view === 'map' ? 'Hide map' : 'Show on map' }}
      </BaseButton>
    </div>
    <p v-if="error" role="alert" class="text-sm text-red-700">{{ error }}</p>
    <p v-if="filters.near" class="flex flex-wrap items-center gap-2 text-sm" data-testid="near">
      <label>
        Within
        <select
          :value="filters.radius"
          class="rounded-md border border-slate-300 bg-white px-2 py-1"
          @change="emit('change', { radius: ($event.target as HTMLSelectElement).value })"
        >
          <option v-for="r in RADII" :key="r" :value="r">{{ r }} km</option>
        </select>
        of {{ filters.place || 'the chosen point' }}
      </label>
      <button
        type="button"
        class="text-slate-600 hover:underline"
        @click="emit('change', { near: null, place: '', sort: '' })"
      >
        Anywhere
      </button>
    </p>
    <p v-else-if="filters.bbox" class="flex items-center gap-2 text-sm" data-testid="area">
      Only the area chosen on the map
      <button
        type="button"
        class="text-slate-600 hover:underline"
        @click="emit('change', { bbox: null })"
      >
        Anywhere
      </button>
    </p>
  </section>
</template>
