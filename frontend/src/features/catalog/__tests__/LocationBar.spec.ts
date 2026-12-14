import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as geo from '@/api/geo'

import { parseQuery } from '../catalogQuery'
import LocationBar from '../LocationBar.vue'

vi.mock('@/api/geo')

function mountBar() {
  return mount(LocationBar, { props: { filters: parseQuery({}) } })
}

function stubGeolocation(getCurrentPosition: Geolocation['getCurrentPosition']): void {
  vi.stubGlobal('navigator', { geolocation: { getCurrentPosition } })
}

const nearMe = (wrapper: ReturnType<typeof mountBar>) =>
  wrapper.findAll('button').find((b) => b.text() === 'Near me')!

describe('LocationBar', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.unstubAllGlobals()
  })

  it('searches on Enter and filters by the chosen place', async () => {
    vi.mocked(geo.searchPlaces).mockResolvedValue([
      { label: 'Kyiv, Ukraine', lat: 50.4501, lng: 30.5234, city: 'Kyiv', country: 'Ukraine' },
    ])
    const wrapper = mountBar()

    await wrapper.get('input').setValue('kyiv')
    expect(geo.searchPlaces).not.toHaveBeenCalled()
    await wrapper.get('input').trigger('keydown', { key: 'Enter' })
    await flushPromises()
    await wrapper.get('[data-testid=places] button').trigger('click')

    expect(wrapper.emitted('change')).toEqual([
      [{ near: { lat: 50.45, lng: 30.52 }, place: 'Kyiv', bbox: null, sort: '' }],
    ])
  })

  it('rounds the position of the visitor before using it', async () => {
    stubGeolocation((success) =>
      success({ coords: { latitude: 49.839683, longitude: 24.029717 } } as GeolocationPosition),
    )
    const wrapper = mountBar()

    await nearMe(wrapper).trigger('click')

    expect(wrapper.emitted('change')![0]).toEqual([
      { near: { lat: 49.84, lng: 24.03 }, place: 'you', bbox: null, sort: '' },
    ])
  })

  it('explains a refused permission', async () => {
    stubGeolocation((_, failure) =>
      failure!({ code: 1, PERMISSION_DENIED: 1 } as GeolocationPositionError),
    )
    const wrapper = mountBar()

    await nearMe(wrapper).trigger('click')

    expect(wrapper.get('[role=alert]').text()).toContain('Search for your city instead')
    expect(wrapper.emitted('change')).toBeUndefined()
  })

  it('opens and closes the map', async () => {
    const wrapper = mountBar()
    const toggle = wrapper.get('[data-testid=toggle-map]')
    expect(toggle.text()).toBe('Show on map')
    await toggle.trigger('click')

    await wrapper.setProps({ filters: parseQuery({ view: 'map' }) })
    expect(toggle.text()).toBe('Hide map')
    await toggle.trigger('click')

    expect(wrapper.emitted('change')).toEqual([[{ view: 'map' }], [{ view: 'list' }]])
  })
})
