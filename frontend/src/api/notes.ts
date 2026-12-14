import { isAxiosError } from 'axios'

import type { components } from './schema'
import { http } from './http'

type Schemas = components['schemas']

export type SessionNotes = Schemas['SessionNotesRead']
export type SummaryWrite = Schemas['SummaryWrite']

/** Null while there are none, or the mentor hasn't shared them with the mentee. */
export async function fetchNotes(bookingId: string): Promise<SessionNotes | null> {
  try {
    return (await http.get<SessionNotes>(`/bookings/${bookingId}/notes`)).data
  } catch (error) {
    if (isAxiosError(error) && error.response?.status === 404) return null
    throw error
  }
}

export async function saveNotes(bookingId: string, notes: string): Promise<SessionNotes> {
  return (await http.put<SessionNotes>(`/bookings/${bookingId}/notes`, { notes })).data
}

export async function shareSummary(bookingId: string, body: SummaryWrite): Promise<SessionNotes> {
  return (await http.put<SessionNotes>(`/bookings/${bookingId}/notes/summary`, body)).data
}
