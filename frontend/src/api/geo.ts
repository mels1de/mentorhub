import type { components } from './schema'
import { http } from './http'

export type Place = components['schemas']['PlaceRead']

export async function searchPlaces(q: string): Promise<Place[]> {
  return (await http.get<Place[]>('/geo/places', { params: { q } })).data
}
