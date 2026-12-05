import type { components } from './schema'
import { http } from './http'

type Schemas = components['schemas']

export type Availability = Schemas['AvailabilityRead']
export type TimeWindow = Schemas['TimeWindow']
export type WeeklyWindow = Schemas['WeeklyWindow']
export type WeeklyScheduleWrite = Schemas['WeeklyScheduleWrite']
export type OverrideWrite = Schemas['OverrideWrite']
export type DateRange = Pick<OverrideWrite, 'start_date' | 'end_date'>

const OWN = '/mentors/me/availability'

export async function fetchOwnAvailability(): Promise<Availability> {
  return (await http.get<Availability>(OWN)).data
}

export async function saveWeeklySchedule(body: WeeklyScheduleWrite): Promise<Availability> {
  return (await http.put<Availability>(OWN, body)).data
}

export async function setOverrides(body: OverrideWrite): Promise<Availability> {
  return (await http.put<Availability>(`${OWN}/overrides`, body)).data
}

export async function clearOverrides(params: DateRange): Promise<Availability> {
  return (await http.delete<Availability>(`${OWN}/overrides`, { params })).data
}
