import type { Feature, FeatureCollection, Point } from 'geojson'

import type { MapPoint } from '@/api/mentors'

import type { Bbox, GeoPointValue } from './catalogQuery'

export function toFeatures(points: MapPoint[]): FeatureCollection<Point> {
  return {
    type: 'FeatureCollection',
    features: points.map((p): Feature<Point> => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [p.lng, p.lat] },
      properties: { id: p.id, price: `$${Math.round(Number(p.hourly_rate))}` },
    })),
  }
}

/** The map lets people pan around the globe more than once; the API wants -180..180. */
export function normalizeBounds(west: number, south: number, east: number, north: number): Bbox {
  const round = (n: number) => Math.round(n * 1000) / 1000
  const wrap = (lng: number) => ((((lng + 180) % 360) + 360) % 360) - 180
  const [s, n] = [round(Math.max(south, -90)), round(Math.min(north, 90))]
  if (east - west >= 360) return [-180, s, 180, n]
  return [round(wrap(west)), s, round(wrap(east)), n]
}

const KM_PER_DEGREE = 111.32

/** The box around a search circle, as [west, south, east, north]. */
export function circleBounds({ lat, lng }: GeoPointValue, radiusKm: number): Bbox {
  const dLat = radiusKm / KM_PER_DEGREE
  const dLng = dLat / Math.max(Math.cos((lat * Math.PI) / 180), 0.01)
  return [lng - dLng, Math.max(lat - dLat, -85), lng + dLng, Math.min(lat + dLat, 85)]
}

export function pointsBounds(points: MapPoint[]): Bbox | null {
  if (!points.length) return null
  const lngs = points.map((p) => p.lng)
  const lats = points.map((p) => p.lat)
  return [Math.min(...lngs), Math.min(...lats), Math.max(...lngs), Math.max(...lats)]
}
