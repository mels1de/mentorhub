import { describe, expect, it } from 'vitest'

import { PAGE_SIZE, parseQuery, toApiParams, toQuery } from '../catalogQuery'

describe('catalog URL state', () => {
  it('reads an empty URL as defaults', () => {
    expect(parseQuery({})).toEqual({
      q: '',
      skills: [],
      mode: 'any',
      minPrice: '',
      maxPrice: '',
      minRating: '',
      sort: '',
      page: 1,
    })
  })

  it('round-trips every filter through the URL', () => {
    const query = {
      q: 'olena',
      skill: ['s1', 's2'],
      mode: 'all',
      min_price: '20',
      max_price: '80.50',
      min_rating: '4',
      sort: 'relevance',
      page: '3',
    }

    expect(toQuery(parseQuery(query))).toEqual(query)
  })

  it('drops values the API would reject', () => {
    const filters = parseQuery({
      min_price: '-5',
      max_price: 'abc',
      min_rating: '9',
      sort: 'relevance',
      page: '0',
      mode: 'weird',
      skill: ['s1', 's1'],
    })

    expect(filters).toMatchObject({
      minPrice: '',
      maxPrice: '',
      minRating: '',
      sort: '',
      page: 1,
      mode: 'any',
      skills: ['s1'],
    })
  })

  it('leaves defaults out of the URL', () => {
    expect(toQuery(parseQuery({ mode: 'all', skill: 's1', page: '1' }))).toEqual({ skill: ['s1'] })
  })

  it('builds API parameters, ignoring a one-letter search', () => {
    const params = toApiParams(parseQuery({ q: 'a', skill: ['s1'], min_rating: '4.5', page: '2' }))

    expect(params).toEqual({
      page: 2,
      size: PAGE_SIZE,
      skill_ids: ['s1'],
      skills_mode: 'any',
      min_rating: '4.5',
    })
  })
})
