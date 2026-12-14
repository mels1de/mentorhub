import { describe, expect, it } from 'vitest'

import { circleBounds, normalizeBounds } from '../mapData'

describe('map bounds', () => {
  it('keeps an ordinary view', () => {
    expect(normalizeBounds(29.12345, 49, 31, 51)).toEqual([29.123, 49, 31, 51])
  })

  it('wraps a view after panning around the globe', () => {
    expect(normalizeBounds(390, 49, 400, 51)).toEqual([30, 49, 40, 51])
  })

  it('crosses the 180 degree line with west greater than east', () => {
    expect(normalizeBounds(170, -30, 190, 0)).toEqual([170, -30, -170, 0])
  })

  it('covers the whole world when zoomed out', () => {
    expect(normalizeBounds(-300, -95, 300, 95)).toEqual([-180, -90, 180, 90])
  })

  it('makes circles wider in degrees away from the equator', () => {
    const [west, south, east, north] = circleBounds({ lat: 60, lng: 0 }, 111.32)

    expect([south, north]).toEqual([59, 61])
    expect(east - west).toBeCloseTo(4)
  })
})
