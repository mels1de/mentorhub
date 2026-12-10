import { describe, expect, it } from 'vitest'

import { addDays, byLocalDay, estimate, startTimes, weekStart } from '../slots'

const iso = (d: Date) => d.toISOString().slice(11, 16)

describe('booking slots', () => {
  it('offers starts every 30 minutes that leave room for the session', () => {
    const windows = [{ start: '2027-01-04T16:00:00Z', end: '2027-01-04T18:00:00Z' }]

    expect(startTimes(windows, 60).map(iso)).toEqual(['16:00', '16:30', '17:00'])
    expect(startTimes(windows, 120).map(iso)).toEqual(['16:00'])
    expect(startTimes(windows, 30).map(iso)).toEqual(['16:00', '16:30', '17:00', '17:30'])
  })

  it('starts on the next quarter hour and skips windows too short', () => {
    const windows = [
      { start: '2027-01-04T09:07:00Z', end: '2027-01-04T10:30:00Z' },
      { start: '2027-01-04T12:00:00Z', end: '2027-01-04T12:45:00Z' },
    ]

    expect(startTimes(windows, 60).map(iso)).toEqual(['09:15'])
  })

  it('groups starts by the local date of a given zone', () => {
    const starts = [new Date('2027-01-04T22:30:00Z'), new Date('2027-01-05T08:00:00Z')]

    expect([...byLocalDay(starts, 'UTC').keys()]).toEqual(['2027-01-04', '2027-01-05'])
    expect([...byLocalDay(starts, 'Europe/Kyiv').keys()]).toEqual(['2027-01-05'])
  })

  it('computes week boundaries and prices', () => {
    const start = weekStart(1, new Date(2027, 0, 4, 15, 30))

    expect([start.getDate(), start.getHours()]).toEqual([11, 0])
    expect(addDays(start, 7).getDate()).toBe(18)
    expect(estimate('45.50', 90)).toBe('68.25')
  })
})
