import { describe, expect, it } from 'vitest'

import type { Booking } from '@/api/bookings'

import { availableActions } from '../actions'

const NOW = new Date('2027-01-04T12:00:00Z')

function booking(status: Booking['status'], start: string): Booking {
  const end = new Date(Date.parse(start) + 3_600_000).toISOString()
  return {
    id: 'b1',
    mentor: { id: 'm1', display_name: 'Olena' },
    mentee_id: 'u1',
    start,
    end,
    duration_minutes: 60,
    status,
    price: '45.00',
    note: null,
    cancelled_by: null,
    cancel_reason: null,
    created_at: '2027-01-01T00:00:00Z',
  }
}

const FUTURE = '2027-01-05T10:00:00Z'
const PAST = '2027-01-03T10:00:00Z'

describe('available booking actions', () => {
  it.each([
    ['pending', FUTURE, 'mentor', ['confirm', 'decline']],
    ['pending', FUTURE, 'mentee', ['cancel']],
    ['confirmed', FUTURE, 'mentor', ['cancel']],
    ['confirmed', FUTURE, 'mentee', ['cancel']],
    ['confirmed', PAST, 'mentor', ['complete']],
    ['confirmed', PAST, 'mentee', []],
    ['pending', PAST, 'mentor', []],
    ['completed', PAST, 'mentor', []],
    ['cancelled', FUTURE, 'mentee', []],
  ] as const)('%s at %s for the %s → %j', (status, start, viewer, expected) => {
    expect(availableActions(booking(status, start), viewer, NOW)).toEqual(expected)
  })
})
