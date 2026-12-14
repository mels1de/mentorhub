import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import type { MapPoint } from '@/api/mentors'

import type { Bbox } from '../catalogQuery'
import MentorMap from '../MentorMap.vue'

type Handler = (event: Record<string, unknown>) => unknown

const fake = vi.hoisted(() => {
  const handlers = new Map<string, Handler>()
  const source = {
    setData: vi.fn<(data: { features: unknown[] }) => void>(),
    getClusterExpansionZoom: vi.fn<(id: number) => Promise<number>>(),
    getClusterLeaves: vi.fn<() => Promise<{ properties: { id: string } }[]>>(),
  }
  const map = {
    addControl: vi.fn<() => void>(),
    addSource: vi.fn<(id: string, spec: { data: { features: unknown[] } }) => void>(),
    addLayer: vi.fn<() => void>(),
    getSource: () => source,
    getCanvas: () => ({ style: {} }),
    fitBounds: vi.fn<(bounds: Bbox) => void>(),
    easeTo: vi.fn<(options: { zoom: number }) => void>(),
    remove: vi.fn<() => void>(),
    getBounds: () => ({
      getWest: () => 30,
      getSouth: () => 50,
      getEast: () => 31,
      getNorth: () => 51,
    }),
    on: (event: string, layerOrHandler: string | Handler, handler?: Handler) => {
      const key = typeof layerOrHandler === 'string' ? `${event}:${layerOrHandler}` : event
      handlers.set(key, typeof layerOrHandler === 'string' ? handler! : layerOrHandler)
    },
  }
  return { handlers, source, map }
})

vi.mock('maplibre-gl', () => ({
  Map: function FakeMap() {
    return fake.map
  },
  NavigationControl: function FakeControl() {},
  GeoJSONSource: function FakeSource() {},
  setWorkerUrl: () => undefined,
}))
vi.mock('maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url', () => ({ default: 'worker.js' }))

function point(id: string): MapPoint {
  return {
    id,
    display_name: `Mentor ${id}`,
    headline: 'Engineer',
    hourly_rate: '45.00',
    rating_avg: null,
    reviews_count: 0,
    city: 'Kyiv',
    lat: 50.45,
    lng: 30.52,
  }
}

async function fire(key: string, event: Record<string, unknown> = {}): Promise<void> {
  await fake.handlers.get(key)!(event)
  await flushPromises()
}

async function mountMap(points: MapPoint[], view: Bbox | null = [30, 50, 31, 51]) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/mentors/:id', name: 'mentor', component: { template: '<div />' } }],
  })
  const wrapper = mount(MentorMap, { props: { points, view }, global: { plugins: [router] } })
  await fire('load')
  return wrapper
}

const cluster = {
  features: [
    { properties: { cluster_id: 7 }, geometry: { type: 'Point', coordinates: [30.52, 50.45] } },
  ],
}

describe('MentorMap', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fake.handlers.clear()
  })

  it('draws the mentors and looks at the chosen place', async () => {
    await mountMap([point('a'), point('b')])

    expect(fake.map.addSource.mock.calls[0]![1].data.features).toHaveLength(2)
    expect(fake.map.fitBounds.mock.calls[0]![0]).toEqual([30, 50, 31, 51])
  })

  it('offers to search the area only after a person moves the map', async () => {
    const wrapper = await mountMap([point('a')], [0, 0, 1, 1])

    await fire('moveend')
    expect(wrapper.find('[data-testid=search-area]').exists()).toBe(false)

    await fire('moveend', { originalEvent: {} })
    await wrapper.get('[data-testid=search-area]').trigger('click')
    expect(wrapper.emitted('searchArea')).toEqual([[[30, 50, 31, 51]]])

    fake.map.fitBounds.mockClear()
    await wrapper.setProps({ view: [30, 50, 31, 51] })
    expect(fake.map.fitBounds).not.toHaveBeenCalled()
  })

  it('shows a card for a clicked mentor and drops it when the results change', async () => {
    const wrapper = await mountMap([point('a'), point('b')])

    await fire('click:mentors', { features: [{ properties: { id: 'b' } }] })
    expect(wrapper.get('[data-testid=map-card]').text()).toContain('Mentor b')

    await wrapper.setProps({ points: [point('a')] })
    expect(wrapper.find('[data-testid=map-card]').exists()).toBe(false)
    expect(fake.source.setData).toHaveBeenCalledOnce()
  })

  it('zooms into a cluster', async () => {
    fake.source.getClusterExpansionZoom.mockResolvedValue(9)
    await mountMap([point('a'), point('b')])

    await fire('click:clusters', cluster)

    expect(fake.map.easeTo.mock.calls[0]![0]).toMatchObject({ zoom: 9 })
  })

  it('lists mentors who share one point instead of zooming forever', async () => {
    fake.source.getClusterExpansionZoom.mockResolvedValue(15)
    fake.source.getClusterLeaves.mockResolvedValue([
      { properties: { id: 'a' } },
      { properties: { id: 'b' } },
    ])
    const wrapper = await mountMap([point('a'), point('b')])

    await fire('click:clusters', cluster)

    expect(wrapper.get('[data-testid=map-card]').text()).toMatch(/Mentor a.*Mentor b/s)
    expect(fake.map.easeTo).not.toHaveBeenCalled()
  })
})
