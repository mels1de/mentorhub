<script setup lang="ts">
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { computed, defineAsyncComponent, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchMapPoints, searchMentors } from '@/api/mentors'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import SelectMenu from '@/components/ui/SelectMenu.vue'
import { useAllSkills } from '@/features/mentor/useOwnMentor'

import CatalogFiltersPanel from './CatalogFiltersPanel.vue'
import {
  SORTS,
  parseQuery,
  toApiParams,
  toMapParams,
  toQuery,
  type CatalogFilters,
} from './catalogQuery'
import LocationBar from './LocationBar.vue'
import { circleBounds, pointsBounds } from './mapData'
import MentorCardItem from './MentorCardItem.vue'

// The map library is several times larger than the rest of the app: load it only when used.
const MentorMap = defineAsyncComponent(() => import('./MentorMap.vue'))

const SEARCH_DELAY_MS = 300

const route = useRoute()
const router = useRouter()
const skills = useAllSkills()

// The URL is the single source of truth: reload, back button and shared links just work.
const filters = computed(() => parseQuery(route.query))
const params = computed(() => toApiParams(filters.value))

const results = useQuery({
  queryKey: computed(() => ['mentors', 'search', params.value]),
  queryFn: ({ signal }) => searchMentors(params.value, signal),
  // Keep the old page on screen while the next one loads, instead of flashing "Loading".
  placeholderData: keepPreviousData,
})

const showMap = computed(() => filters.value.view === 'map')
const mapParams = computed(() => toMapParams(filters.value))
const markers = useQuery({
  queryKey: computed(() => ['mentors', 'map', mapParams.value]),
  queryFn: ({ signal }) => fetchMapPoints(mapParams.value, signal),
  enabled: showMap,
  placeholderData: keepPreviousData,
})
const points = computed(() => markers.data.value?.points ?? [])
/** Where the map should look: the chosen circle or area, otherwise every match. */
const mapView = computed(() => {
  const { near, radius, bbox } = filters.value
  if (near) return circleBounds(near, Number(radius))
  return bbox ?? pointsBounds(points.value)
})

function update(patch: Partial<CatalogFilters>): void {
  // Any filter change starts again from page 1; only the pager keeps its page.
  const next = { ...filters.value, page: 1, ...patch }
  void router.replace({ query: toQuery(next) })
}

const search = ref(filters.value.q)
let timer: ReturnType<typeof setTimeout> | undefined
watch(search, (value) => {
  clearTimeout(timer)
  timer = setTimeout(() => {
    const q = value.trim()
    const sort = !q && filters.value.sort === 'relevance' ? '' : filters.value.sort
    update({ q, sort })
  }, SEARCH_DELAY_MS)
})
watch(
  () => filters.value.q,
  (q) => {
    if (q !== search.value.trim()) search.value = q
  },
)
onBeforeUnmount(() => clearTimeout(timer))

const sortOptions = computed(() =>
  SORTS.filter(
    (s) =>
      // Already there as the default, unless this URL asks for it by name.
      (s.label !== defaultSort.value || s.value === filters.value.sort) &&
      (s.value !== 'relevance' || filters.value.q.length >= 2) &&
      (s.value !== 'distance' || filters.value.near !== null),
  ),
)
const hasFilters = computed(
  () => Object.keys(toQuery({ ...filters.value, page: 1, view: 'list' })).length > 0,
)
const defaultSort = computed(() => {
  if (filters.value.q.length >= 2) return 'Best match'
  return filters.value.near ? 'Nearest' : 'Newest'
})

function clearFilters(): void {
  const query: Record<string, string> = showMap.value ? { view: 'map' } : {}
  void router.replace({ query }).then(() => (search.value = ''))
}
const page = computed(() => results.data.value)
// Phones only: there the filters would push every mentor below the fold.
const showFilters = ref(false)
</script>

<template>
  <main class="mx-auto max-w-6xl space-y-6 p-6">
    <header class="space-y-3">
      <h1 class="text-2xl font-semibold">Find a mentor</h1>
      <input
        v-model="search"
        type="search"
        placeholder="Search by name or expertise, e.g. Python, Vue lead"
        aria-label="Search mentors"
        class="block w-full rounded-lg border border-slate-300 bg-white px-4 py-3 shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
      />
      <LocationBar :filters="filters" @change="update" />
    </header>

    <div class="grid gap-6 md:grid-cols-[16rem_1fr]">
      <button
        type="button"
        class="rounded-lg bg-white px-4 py-2 text-sm font-medium shadow-sm ring-1 ring-slate-300 md:hidden"
        :aria-expanded="showFilters"
        @click="showFilters = !showFilters"
      >
        {{ showFilters ? 'Hide filters' : 'Filters' }}
      </button>
      <CatalogFiltersPanel
        :class="!showFilters && 'max-md:hidden'"
        :filters="filters"
        :skills="skills.data.value ?? []"
        @change="update"
      />

      <section class="space-y-4" aria-live="polite">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <p class="text-sm text-slate-600" data-testid="total">
            <template v-if="page"
              >{{ page.total }} {{ page.total === 1 ? 'mentor' : 'mentors' }}</template
            >
          </p>
          <div class="flex items-center gap-3">
            <div class="flex rounded-md ring-1 ring-slate-300" role="group" aria-label="View">
              <button
                v-for="view in ['list', 'map'] as const"
                :key="view"
                type="button"
                :aria-pressed="filters.view === view"
                :class="[
                  'px-3 py-2 text-sm capitalize first:rounded-l-md last:rounded-r-md',
                  filters.view === view ? 'bg-indigo-600 text-white' : 'bg-white hover:bg-slate-50',
                ]"
                @click="update({ view, page: filters.page })"
              >
                {{ view }}
              </button>
            </div>
            <button
              v-if="hasFilters"
              type="button"
              class="text-sm text-slate-600 hover:underline"
              @click="clearFilters"
            >
              Clear filters
            </button>
            <SelectMenu
              :model-value="filters.sort"
              label="Sort"
              :options="[{ value: '' as const, label: defaultSort }, ...sortOptions]"
              @update:model-value="update({ sort: $event })"
            />
          </div>
        </div>

        <template v-if="showMap">
          <MentorMap
            :points="points"
            :view="mapView"
            @search-area="update({ bbox: $event, near: null, place: '', sort: '' })"
          />
          <p v-if="markers.data.value?.truncated" class="text-sm text-slate-600">
            Too many mentors to show at once: zoom in and search this area to see the rest.
          </p>
        </template>

        <AlertMessage v-if="results.error.value">{{
          toProblem(results.error.value).detail
        }}</AlertMessage>
        <div v-else-if="!page" role="status" class="space-y-3">
          <span class="sr-only">Loading mentors…</span>
          <div v-for="n in 4" :key="n" class="h-32 animate-pulse rounded-2xl bg-slate-200/70" />
        </div>
        <div
          v-else-if="!page.items.length"
          class="rounded-lg border border-dashed border-slate-300 p-8 text-center text-slate-600"
          data-testid="empty"
        >
          No mentors match these filters. Try fewer skills, a wider price range or a larger area.
        </div>
        <template v-else>
          <div
            :class="[
              'space-y-3 transition-opacity',
              results.isPlaceholderData.value && 'opacity-60',
            ]"
          >
            <MentorCardItem
              v-for="(mentor, index) in page.items"
              :key="mentor.id"
              :mentor="mentor"
              class="stagger"
              :style="{ '--i': index }"
            />
          </div>
          <nav v-if="page.pages > 1" class="flex items-center justify-between" aria-label="Pages">
            <BaseButton
              variant="secondary"
              :disabled="filters.page <= 1"
              @click="update({ page: filters.page - 1 })"
            >
              Previous
            </BaseButton>
            <span class="text-sm text-slate-600">Page {{ page.page }} of {{ page.pages }}</span>
            <BaseButton
              variant="secondary"
              :disabled="filters.page >= page.pages"
              @click="update({ page: filters.page + 1 })"
            >
              Next
            </BaseButton>
          </nav>
        </template>
      </section>
    </div>
  </main>
</template>
