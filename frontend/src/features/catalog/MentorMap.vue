<script setup lang="ts">
import 'maplibre-gl/dist/maplibre-gl.css'

import { GeoJSONSource, Map as MapLibreMap, NavigationControl, setWorkerUrl } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { computed, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from 'vue'
import { RouterLink } from 'vue-router'

import type { MapPoint } from '@/api/mentors'
import RatingBadge from '@/components/mentor/RatingBadge.vue'
import BaseButton from '@/components/ui/BaseButton.vue'

import type { Bbox } from './catalogQuery'
import { normalizeBounds, toFeatures } from './mapData'

const props = defineProps<{ points: MapPoint[]; view: Bbox | null }>()
const emit = defineEmits<{ searchArea: [bbox: Bbox] }>()

const STYLE_URL = 'https://tiles.openfreemap.org/styles/liberty'
const SOURCE = 'mentors'
const CLUSTER_MAX_ZOOM = 14

setWorkerUrl(workerUrl)

const container = useTemplateRef<HTMLDivElement>('container')
const moved = ref(false)
const failed = ref(false)
const selectedIds = ref<string[]>([])
const selected = computed(() => props.points.filter((p) => selectedIds.value.includes(p.id)))

let map: MapLibreMap | undefined
let searchedArea: string | undefined

onMounted(() => {
  try {
    map = new MapLibreMap({
      container: container.value!,
      style: STYLE_URL,
      center: [15, 50],
      zoom: 3,
      // Two fingers / Ctrl to zoom, so scrolling the page doesn't get stuck on the map.
      cooperativeGestures: true,
    })
  } catch {
    failed.value = true // no WebGL
    return
  }
  map.addControl(new NavigationControl({ showCompass: false }), 'top-right')
  map.on('load', addLayers)
  // originalEvent is set only when a person moved the map, not for our own fitBounds.
  map.on('moveend', (event) => {
    if (event.originalEvent) moved.value = true
  })
})
onBeforeUnmount(() => map?.remove())

watch(
  () => props.points,
  (points) => {
    selectedIds.value = []
    source()?.setData(toFeatures(points))
  },
)
// By value: an equal box in a new array must not move the map.
watch(
  () => props.view?.join(),
  (view) => {
    // The map already shows the area it just asked for; fitting again would zoom it out.
    if (view !== searchedArea) fit()
  },
)

function source(): GeoJSONSource | undefined {
  return map?.getSource<GeoJSONSource>(SOURCE)
}

function fit(): void {
  if (!map || !props.view) return
  const [west, south, east, north] = props.view
  moved.value = false
  map.fitBounds([west, south, east < west ? east + 360 : east, north], {
    padding: 48,
    maxZoom: 12,
  })
}

function addLayers(): void {
  if (!map) return
  map.addSource(SOURCE, {
    type: 'geojson',
    data: toFeatures(props.points),
    cluster: true,
    clusterMaxZoom: CLUSTER_MAX_ZOOM,
    clusterRadius: 50,
  })
  const labels = { 'text-font': ['Noto Sans Bold'], 'text-allow-overlap': true }
  map.addLayer({
    id: 'clusters',
    type: 'circle',
    source: SOURCE,
    filter: ['has', 'point_count'],
    paint: {
      'circle-color': '#4f46e5',
      'circle-radius': ['step', ['get', 'point_count'], 18, 10, 24, 50, 32],
      'circle-stroke-width': 3,
      'circle-stroke-color': '#c7d2fe',
    },
  })
  map.addLayer({
    id: 'cluster-count',
    type: 'symbol',
    source: SOURCE,
    filter: ['has', 'point_count'],
    layout: { ...labels, 'text-field': '{point_count_abbreviated}', 'text-size': 14 },
    paint: { 'text-color': '#ffffff' },
  })
  map.addLayer({
    id: 'mentors',
    type: 'circle',
    source: SOURCE,
    filter: ['!', ['has', 'point_count']],
    paint: {
      'circle-color': '#ffffff',
      'circle-radius': 18,
      'circle-stroke-width': 2,
      'circle-stroke-color': '#4f46e5',
    },
  })
  map.addLayer({
    id: 'mentor-price',
    type: 'symbol',
    source: SOURCE,
    filter: ['!', ['has', 'point_count']],
    layout: { ...labels, 'text-field': '{price}', 'text-size': 12 },
    paint: { 'text-color': '#3730a3' },
  })

  map.on('click', 'mentors', (event) => {
    selectedIds.value = (event.features ?? []).map((f) => String(f.properties.id))
  })
  map.on('click', 'clusters', async (event) => {
    const cluster = event.features?.[0]
    const mentors = source()
    if (!cluster || !mentors || cluster.geometry.type !== 'Point') return
    const id = Number(cluster.properties.cluster_id)
    const zoom = await mentors.getClusterExpansionZoom(id)
    if (zoom > CLUSTER_MAX_ZOOM) {
      // Same rounded point: zooming in would never separate them, so list them.
      const leaves = await mentors.getClusterLeaves(id, 20, 0)
      selectedIds.value = leaves.map((leaf) => String(leaf.properties?.id))
    } else {
      map?.easeTo({ center: cluster.geometry.coordinates as [number, number], zoom })
    }
  })
  for (const layer of ['mentors', 'clusters']) {
    map.on('mouseenter', layer, () => (map!.getCanvas().style.cursor = 'pointer'))
    map.on('mouseleave', layer, () => (map!.getCanvas().style.cursor = ''))
  }
  fit()
}

function searchArea(): void {
  if (!map) return
  const b = map.getBounds()
  const area = normalizeBounds(b.getWest(), b.getSouth(), b.getEast(), b.getNorth())
  searchedArea = area.join()
  emit('searchArea', area)
  moved.value = false
}
</script>

<template>
  <div class="relative h-112 overflow-hidden rounded-lg ring-1 ring-slate-200">
    <div ref="container" class="h-full" role="region" aria-label="Map of mentors" />
    <p
      v-if="failed"
      role="alert"
      class="absolute inset-0 grid place-items-center bg-slate-100 p-6 text-slate-600"
    >
      Your browser can't show the map. The list below has the same mentors.
    </p>
    <div v-if="moved" class="absolute top-3 left-1/2 -translate-x-1/2">
      <BaseButton data-testid="search-area" @click="searchArea">Search this area</BaseButton>
    </div>
    <div
      v-if="selected.length"
      class="absolute bottom-3 left-3 max-h-64 w-72 space-y-3 overflow-y-auto rounded-lg bg-white p-4 shadow-lg"
      data-testid="map-card"
    >
      <button
        type="button"
        aria-label="Close"
        class="absolute top-2 right-3 text-slate-500 hover:text-slate-900"
        @click="selectedIds = []"
      >
        ✕
      </button>
      <div v-for="mentor in selected" :key="mentor.id" class="space-y-1 pr-4">
        <RouterLink
          :to="{ name: 'mentor', params: { id: mentor.id } }"
          class="font-semibold hover:text-indigo-700"
          >{{ mentor.display_name }}</RouterLink
        >
        <p class="text-sm text-slate-700">{{ mentor.headline }}</p>
        <div class="flex items-center justify-between text-sm">
          <RatingBadge :rating="mentor.rating_avg" :count="mentor.reviews_count" />
          <span class="font-medium">${{ mentor.hourly_rate }}/h</span>
        </div>
      </div>
    </div>
  </div>
</template>
