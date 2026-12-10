import type { LocationQuery } from 'vue-router'

import type { MentorSearch, MentorSort, SkillsMode } from '@/api/mentors'

export const PAGE_SIZE = 12

export const SORTS: readonly { value: MentorSort; label: string }[] = [
  { value: 'relevance', label: 'Best match' },
  { value: 'rating', label: 'Top rated' },
  { value: 'price_asc', label: 'Price: low to high' },
  { value: 'price_desc', label: 'Price: high to low' },
  { value: 'newest', label: 'Newest' },
]

export const RATINGS = [
  { value: '', label: 'Any rating' },
  { value: '4.5', label: '4.5 and up' },
  { value: '4', label: '4 and up' },
  { value: '3', label: '3 and up' },
] as const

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

/** Read filters from the URL, dropping anything invalid instead of sending it to the API. */
export function parseQuery(query: LocationQuery): CatalogFilters {
  const sort = one(query.sort)
  const rating = one(query.min_rating)
  const page = Number(one(query.page))
  const q = one(query.q)
  return {
    q,
    skills: [...new Set(many(query.skill))],
    mode: one(query.mode) === 'all' ? 'all' : 'any',
    minPrice: PRICE.test(one(query.min_price)) ? one(query.min_price) : '',
    maxPrice: PRICE.test(one(query.max_price)) ? one(query.max_price) : '',
    minRating: RATINGS.some((r) => r.value === rating) ? rating : '',
    // "Best match" needs a search text; without one the API would answer 422.
    sort:
      SORT_VALUES.has(sort) && (sort !== 'relevance' || q.length >= 2) ? (sort as MentorSort) : '',
    page: Number.isInteger(page) && page >= 1 ? page : 1,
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
  return query
}

export function toApiParams(filters: CatalogFilters): MentorSearch {
  return {
    page: filters.page,
    size: PAGE_SIZE,
    ...(filters.q.length >= 2 && { q: filters.q }),
    ...(filters.skills.length && { skill_ids: filters.skills, skills_mode: filters.mode }),
    ...(filters.minPrice && { min_price: filters.minPrice }),
    ...(filters.maxPrice && { max_price: filters.maxPrice }),
    ...(filters.minRating && { min_rating: filters.minRating }),
    ...(filters.sort && { sort: filters.sort }),
  }
}
