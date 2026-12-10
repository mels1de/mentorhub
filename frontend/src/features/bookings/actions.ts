import type { Booking, BookingAction } from '@/api/bookings'

export type Viewer = 'mentee' | 'mentor'

/**
 * Buttons to offer, mirroring the backend transition table (bookings/states.py). The API
 * still decides; this only avoids offering moves that would be refused.
 */
export function availableActions(
  booking: Booking,
  viewer: Viewer,
  now = new Date(),
): BookingAction[] {
  const started = now >= new Date(booking.start)
  const ended = now >= new Date(booking.end)
  const actions: BookingAction[] = []
  if (booking.status === 'pending' && !started) {
    if (viewer === 'mentor') actions.push('confirm', 'decline')
    else actions.push('cancel')
  }
  if (booking.status === 'confirmed' && !started) actions.push('cancel')
  if (booking.status === 'confirmed' && ended && viewer === 'mentor') actions.push('complete')
  return actions
}

export const ACTION_LABELS: Record<BookingAction, string> = {
  confirm: 'Confirm',
  decline: 'Decline',
  cancel: 'Cancel',
  complete: 'Mark as completed',
}

export const STATUS_STYLES: Record<Booking['status'], string> = {
  pending: 'bg-amber-100 text-amber-800',
  confirmed: 'bg-emerald-100 text-emerald-800',
  completed: 'bg-slate-200 text-slate-800',
  cancelled: 'bg-red-100 text-red-800',
  expired: 'bg-slate-100 text-slate-500',
}
