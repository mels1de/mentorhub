import { isAxiosError } from 'axios'

import type { components, operations } from './schema'
import { http } from './http'

type Schemas = components['schemas']

export type Booking = Schemas['BookingRead']
export type BookingCreate = Schemas['BookingCreate']
export type BookingStatus = Schemas['BookingStatus']
export type BookingPage = Schemas['CursorPage_BookingRead_']
export type Period = Schemas['Period']
export type FreeTime = Schemas['MentorAvailability']
export type FreeWindow = Schemas['AvailableWindow']
export type Review = Schemas['ReviewRead']
export type ReviewWrite = Schemas['ReviewWrite']
export type BookingAction = 'confirm' | 'decline' | 'cancel' | 'complete'
export type BookingListParams = NonNullable<
  operations['list_bookings_api_v1_bookings_get']['parameters']['query']
>

export async function fetchFreeTime(mentorId: string, start: Date, end: Date): Promise<FreeTime> {
  const params = { start: start.toISOString(), end: end.toISOString() }
  return (await http.get<FreeTime>(`/mentors/${mentorId}/free-time`, { params })).data
}

export async function createBooking(body: BookingCreate): Promise<Booking> {
  return (await http.post<Booking>('/bookings', body)).data
}

export async function listBookings(params: BookingListParams): Promise<BookingPage> {
  const config = { params, paramsSerializer: { indexes: null } }
  return (await http.get<BookingPage>('/bookings', config)).data
}

export async function actOnBooking(
  id: string,
  action: BookingAction,
  reason?: string,
): Promise<Booking> {
  const body = action === 'cancel' || action === 'decline' ? { reason: reason || null } : undefined
  return (await http.post<Booking>(`/bookings/${id}/${action}`, body)).data
}

/** The booking's review, or null while it has none. */
export async function fetchBookingReview(bookingId: string): Promise<Review | null> {
  try {
    return (await http.get<Review>(`/bookings/${bookingId}/review`)).data
  } catch (error) {
    if (isAxiosError(error) && error.response?.status === 404) return null
    throw error
  }
}

export async function createReview(bookingId: string, body: ReviewWrite): Promise<Review> {
  return (await http.post<Review>(`/bookings/${bookingId}/review`, body)).data
}

export async function updateReview(id: string, body: ReviewWrite): Promise<Review> {
  return (await http.put<Review>(`/reviews/${id}`, body)).data
}

export async function deleteReview(id: string): Promise<void> {
  await http.delete(`/reviews/${id}`)
}
