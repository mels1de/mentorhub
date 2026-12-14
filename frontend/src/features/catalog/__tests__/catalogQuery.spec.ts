import { describe, expect, it } from 'vitest'

import { PAGE_SIZE, parseQuery, toApiParams, toMapParams, toQuery } from '../catalogQuery'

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
      view: 'list',
      near: null,
      place: '',
      radius: '50',
      bbox: null,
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

  it('round-trips a point, its name and a radius', () => {
    const query = { view: 'map', near: '50.45,30.52', place: 'Kyiv', radius: '25' }

    expect(toQuery(parseQuery(query))).toEqual(query)
    expect(toApiParams(parseQuery(query))).toEqual({
      page: 1,
      size: 12,
      lat: 50.45,
      lng: 30.52,
      radius_km: 25,
      sort: 'distance',
    })
  })

  it('sends the area to both the list and the map, but no paging to the map', () => {
    const filters = parseQuery({ bbox: '30,50,31,51', page: '2' })

    expect(toApiParams(filters)).toEqual({ page: 2, size: 12, bbox: '30,50,31,51' })
    expect(toMapParams(filters)).toEqual({ bbox: '30,50,31,51' })
  })

  it.each<Record<string, string>>([
    { near: '91,0' },
    { near: '50' },
    { near: ',' },
    { near: 'a,b' },
    { bbox: '1,2,3' },
    { bbox: '0,50,10,40' },
    { bbox: '-200,0,10,10' },
    { sort: 'distance' },
    { radius: '7' },
  ])('drops an invalid location from the URL: %o', (query) => {
    expect(toQuery(parseQuery(query))).toEqual({})
  })

  it('never keeps an exact position', () => {
    expect(parseQuery({ near: '50.450123,30.523456' }).near).toEqual({ lat: 50.45, lng: 30.52 })
  })
})
