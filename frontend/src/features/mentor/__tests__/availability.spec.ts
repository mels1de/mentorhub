import { flushPromises, mount } from '@vue/test-utils'
import { AxiosError, type AxiosResponse } from 'axios'
import { describe, expect, it, vi } from 'vitest'

import type {
  Availability,
  DateRange,
  OverrideWrite,
  WeeklyScheduleWrite,
} from '@/api/availability'
import { toProblem } from '@/api/problem'

import {
  CLOCK_TIMES,
  browserTimeZone,
  byWeekday,
  nextWindow,
  problemText,
  todayIn,
  toWeekly,
} from '../availability'
import OverridesEditor from '../OverridesEditor.vue'
import WeeklyScheduleEditor from '../WeeklyScheduleEditor.vue'

const saved: Availability = {
  timezone: 'Europe/Kyiv',
  weekly: [
    { weekday: 0, start: '18:00', end: '21:00' },
    { weekday: 2, start: '09:00', end: '10:00' },
  ],
  overrides: [{ date: '2099-01-05', windows: [] }],
}

const saveFn = () => vi.fn<(body: WeeklyScheduleWrite) => Promise<unknown>>()
const setFn = () => vi.fn<(body: OverrideWrite) => Promise<unknown>>()
const clearFn = () => vi.fn<(dates: DateRange) => Promise<unknown>>()

function problem(status: number, body: object): AxiosError {
  const response = { status, data: body, headers: {} } as AxiosResponse
  return new AxiosError('fail', String(status), undefined, undefined, response)
}

describe('availability helpers', () => {
  it('offers quarter hours from 00:00 to 24:00', () => {
    expect(CLOCK_TIMES).toHaveLength(97)
    expect(CLOCK_TIMES.slice(0, 2)).toEqual(['00:00', '00:15'])
    expect(CLOCK_TIMES.at(-1)).toBe('24:00')
  })

  it('groups weekly windows by day and back', () => {
    const days = byWeekday(saved.weekly)

    expect(days).toHaveLength(7)
    expect(days[2]).toEqual([{ start: '09:00', end: '10:00' }])
    expect(toWeekly(days)).toEqual(saved.weekly)
  })

  it('suggests the next hour after the last window', () => {
    expect(nextWindow([])).toEqual({ start: '09:00', end: '10:00' })
    expect(nextWindow([{ start: '18:00', end: '21:00' }])).toEqual({ start: '21:00', end: '22:00' })
    expect(nextWindow([{ start: '22:00', end: '23:30' }])).toEqual({ start: '09:00', end: '10:00' })
  })

  it('counts today in the given zone', () => {
    const now = new Date('2027-01-04T23:30:00Z')

    expect(todayIn('UTC', now)).toBe('2027-01-04')
    expect(todayIn('Europe/Kyiv', now)).toBe('2027-01-05')
  })

  it('reads the first validation message without the Pydantic prefix', () => {
    const error = problem(422, {
      detail: 'Invalid request.',
      errors: [{ loc: ['body'], msg: 'Value error, Windows of the same day must not overlap.' }],
    })

    expect(problemText(toProblem(error))).toBe('Windows of the same day must not overlap.')
  })
})

describe('WeeklyScheduleEditor', () => {
  it('suggests the browser zone for a schedule never saved', () => {
    const wrapper = mount(WeeklyScheduleEditor, {
      props: { availability: { timezone: 'UTC', weekly: [], overrides: [] }, save: saveFn() },
    })

    expect(wrapper.get('[role=combobox]').text()).toBe(browserTimeZone())
  })

  it('adds hours and saves the whole week', async () => {
    const save = saveFn().mockResolvedValue(saved)
    const wrapper = mount(WeeklyScheduleEditor, { props: { availability: saved, save } })

    await wrapper.get('[data-testid=windows-Tuesday] button').trigger('click')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(save).toHaveBeenCalledWith({
      timezone: 'Europe/Kyiv',
      weekly: [
        ...saved.weekly.slice(0, 1),
        { weekday: 1, start: '09:00', end: '10:00' },
        saved.weekly[1],
      ],
    })
    expect(wrapper.text()).toContain('Weekly hours saved.')
  })

  it('shows why the server refused the schedule', async () => {
    const refused = problem(422, {
      errors: [{ loc: ['body'], msg: 'Value error, Unknown time zone.' }],
    })
    const save = saveFn().mockRejectedValue(refused)
    const wrapper = mount(WeeklyScheduleEditor, { props: { availability: saved, save } })

    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.get('[role=alert]').text()).toBe('Unknown time zone.')
  })
})

describe('OverridesEditor', () => {
  it('saves a range of days off', async () => {
    const set = setFn().mockResolvedValue(saved)
    const wrapper = mount(OverridesEditor, {
      props: { availability: saved, set, clear: clearFn() },
    })

    const [from, to] = wrapper.findAll('input[type=date]')
    await from!.setValue('2099-02-01')
    await to!.setValue('2099-02-14')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(set).toHaveBeenCalledWith({
      start_date: '2099-02-01',
      end_date: '2099-02-14',
      windows: [],
    })
  })

  it('saves special hours for one date', async () => {
    const set = setFn().mockResolvedValue(saved)
    const wrapper = mount(OverridesEditor, {
      props: { availability: saved, set, clear: clearFn() },
    })

    await wrapper.findAll('input[type=date]')[0]!.setValue('2099-02-01')
    await wrapper.findAll('input[type=radio]')[1]!.setValue(true)
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(set.mock.calls[0]![0]).toMatchObject({
      start_date: '2099-02-01',
      windows: [{ start: '09:00', end: '10:00' }],
    })
  })

  it('lists special dates and returns one to the weekly hours', async () => {
    const clear = clearFn().mockResolvedValue({ ...saved, overrides: [] })
    const wrapper = mount(OverridesEditor, { props: { availability: saved, set: setFn(), clear } })

    const row = wrapper.get('[data-testid=override]')
    expect(row.text()).toContain('2099-01-05')
    expect(row.text()).toContain('Day off')

    await row.get('button').trigger('click')
    await flushPromises()

    expect(clear).toHaveBeenCalledWith({ start_date: '2099-01-05', end_date: '2099-01-05' })
  })
})
