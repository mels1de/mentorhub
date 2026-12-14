import type { LocationQuery } from 'vue-router'

import type { MentorFilters, MentorSearch, MentorSort, SkillsMode } from '@/api/mentors'

export const PAGE_SIZE = 12

export const SORTS: readonly { value: MentorSort; label: string }[] = [
  { value: 'relevance', label: 'Best match' },
  { value: 'rating', label: 'Top rated' },
  { value: 'price_asc', label: 'Price: low to high' },
  { value: 'price_desc', label: 'Price: high to low' },
  { value: 'newest', label: 'Newest' },
  { value: 'distance', label: 'Nearest' },
]

export const RATINGS = [
  { value: '', label: 'Any rating' },
  { value: '4.5', label: '4.5 and up' },
  { value: '4', label: '4 and up' },
  { value: '3', label: '3 and up' },
] as const

export const RADII = ['10', '25', '50', '100', '250'] as const
const DEFAULT_RADIUS = '50'

export interface GeoPointValue {
  lat: number
  lng: number
}
/** west, south, east, north */
export type Bbox = [number, number, number, number]

/** Everything the catalog shows, as it lives in the URL. Empty string = not set. */
export interface CatalogFilters {
  q: string
  skills: string[]
  mode: SkillsMode
  minPrice: string
  maxPrice: string
  minRating: string
  sort: MentorSort | ''
  page: number
  view: 'list' | 'map'
  near: GeoPointValue | null
  /** What to call `near` on the page. */
  place: string
  radius: string
  /** The area chosen on the map; never together with `near`. */
  bbox: Bbox | null
}

const SORT_VALUES = new Set<string>(SORTS.map((s) => s.value))
const PRICE = /^\d{1,6}(\.\d{1,2})?$/

type QueryValue = LocationQuery[string] | undefined

function one(value: QueryValue): string {
  const first = Array.isArray(value) ? value[0] : value
  return typeof first === 'string' ? first.trim() : ''
}

function many(value: QueryValue): string[] {
  const list = Array.isArray(value) ? value : [value]
  return list.filter((v): v is string => typeof v === 'string' && v.length > 0)
}

function numbers(value: string, count: number): number[] | null {
  const parts = value.split(',')
  const parsed = parts.map(Number)
  const valid = parts.every((p) => p.trim() !== '') && parsed.every(Number.isFinite)
  return valid && parsed.length === count ? parsed : null
}

function parseNear(value: string): GeoPointValue | null {
  const [lat, lng] = numbers(value, 2) ?? []
  if (lat === undefined || lng === undefined) return null
  return Math.abs(lat) <= 90 && Math.abs(lng) <= 180 ? roundPoint({ lat, lng }) : null
}

function parseBbox(value: string): Bbox | null {
  const box = numbers(value, 4) as Bbox | null
  if (!box) return null
  const [west, south, east, north] = box
  const valid =
    Math.abs(west) <= 180 && Math.abs(east) <= 180 && south >= -90 && north <= 90 && south < north
  return valid ? box : null
}

/** About 1 km: the exact position of a visitor must not end up in URLs and logs. */
export function roundPoint({ lat, lng }: GeoPointValue): GeoPointValue {
  const round = (n: number) => Math.round(n * 100) / 100
  return { lat: round(lat), lng: round(lng) }
}

/** Read filters from the URL, dropping anything invalid instead of sending it to the API. */
export function parseQuery(query: LocationQuery): CatalogFilters {
  const sort = one(query.sort)
  const rating = one(query.min_rating)
  const page = Number(one(query.page))
  const q = one(query.q)
  const near = parseNear(one(query.near))
  const radius = one(query.radius)
  const needs = { relevance: q.length >= 2, distance: near !== null } as Record<string, boolean>
  return {
    q,
    skills: [...new Set(many(query.skill))],
    mode: one(query.mode) === 'all' ? 'all' : 'any',
    minPrice: PRICE.test(one(query.min_price)) ? one(query.min_price) : '',
    maxPrice: PRICE.test(one(query.max_price)) ? one(query.max_price) : '',
    minRating: RATINGS.some((r) => r.value === rating) ? rating : '',
    // "Best match" needs a search text and "Nearest" a point, or the API answers 422.
    sort: SORT_VALUES.has(sort) && (needs[sort] ?? true) ? (sort as MentorSort) : '',
    page: Number.isInteger(page) && page >= 1 ? page : 1,
    view: one(query.view) === 'map' ? 'map' : 'list',
    near,
    place: near ? one(query.place).slice(0, 100) : '',
    radius: RADII.some((r) => r === radius) ? radius : DEFAULT_RADIUS,
    bbox: near ? null : parseBbox(one(query.bbox)),
  }
}

/** The shortest URL query for these filters: defaults are left out. */
export function toQuery(filters: CatalogFilters): Record<string, string | string[]> {
  const query: Record<string, string | string[]> = {}
  if (filters.q) query.q = filters.q
  if (filters.skills.length) query.skill = filters.skills
  if (filters.skills.length > 1 && filters.mode === 'all') query.mode = 'all'
  if (filters.minPrice) query.min_price = filters.minPrice
  if (filters.maxPrice) query.max_price = filters.maxPrice
  if (filters.minRating) query.min_rating = filters.minRating
  if (filters.sort) query.sort = filters.sort
  if (filters.page > 1) query.page = String(filters.page)
  if (filters.view === 'map') query.view = 'map'
  if (filters.near) {
    query.near = `${filters.near.lat},${filters.near.lng}`
    if (filters.place) query.place = filters.place
    if (filters.radius !== DEFAULT_RADIUS) query.radius = filters.radius
  } else if (filters.bbox) query.bbox = filters.bbox.join()
  return query
}

/** The filters the list and the map share. */
export function toMapParams(filters: CatalogFilters): MentorFilters {
  return {
    ...(filters.q.length >= 2 && { q: filters.q }),
    ...(filters.skills.length && { skill_ids: filters.skills, skills_mode: filters.mode }),
    ...(filters.minPrice && { min_price: filters.minPrice }),
    ...(filters.maxPrice && { max_price: filters.maxPrice }),
    ...(filters.minRating && { min_rating: filters.minRating }),
    ...(filters.near && { ...filters.near, radius_km: Number(filters.radius) }),
    ...(filters.bbox && { bbox: filters.bbox.join() }),
  }
}

export function toApiParams(filters: CatalogFilters): MentorSearch {
  const sort = filters.sort || (filters.near && filters.q.length < 2 ? 'distance' : '')
  return {
    page: filters.page,
    size: PAGE_SIZE,
    ...toMapParams(filters),
    ...(sort && { sort }),
  }
}
