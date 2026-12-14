import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/api/leads'
import AdminLeadsView from '@/features/admin/AdminLeadsView.vue'

import GetMatchedView from '../GetMatchedView.vue'
import UnsubscribeView from '../UnsubscribeView.vue'

vi.mock('@/api/leads')
const leads = vi.mocked(api)

async function mountAt(component: object, url: string) {
  const stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/get-matched', component: stub },
      { path: '/unsubscribe', component: stub },
      { path: '/admin/leads', component: stub },
      { path: '/mentors', name: 'catalog', component: stub },
    ],
  })
  await router.push(url)
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(component, {
    global: { plugins: [router, [VueQueryPlugin, { queryClient }]] },
  })
  await new Promise((resolve) => setTimeout(resolve, 20))
  await flushPromises()
  return wrapper
}

describe('lead capture', () => {
  beforeEach(() => vi.resetAllMocks())

  it('sends the form with the campaign from the URL', async () => {
    leads.submitLead.mockResolvedValue()
    const wrapper = await mountAt(
      GetMatchedView,
      '/get-matched?utm_source=linkedin&utm_campaign=winter',
    )

    const [name, email] = wrapper.findAll('input:not([type=checkbox])')
    await name!.setValue('Ann Lee')
    await email!.setValue('ann@example.com')
    await wrapper.get('textarea').setValue('Get my first backend job')
    await wrapper.get('[data-testid=consent]').setValue(true)
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(leads.submitLead).toHaveBeenCalledWith({
      name: 'Ann Lee',
      email: 'ann@example.com',
      goal: 'Get my first backend job',
      consent: true,
      utm_source: 'linkedin',
      utm_medium: null,
      utm_campaign: 'winter',
    })
    expect(wrapper.find('[data-testid=sent]').exists()).toBe(true)
  })

  it('requires consent before sending anything', async () => {
    const wrapper = await mountAt(GetMatchedView, '/get-matched')

    const [name, email] = wrapper.findAll('input:not([type=checkbox])')
    await name!.setValue('Ann')
    await email!.setValue('ann@example.com')
    await wrapper.get('textarea').setValue('Learn system design properly')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain('We can only email you with your consent.')
    expect(leads.submitLead).not.toHaveBeenCalled()
  })

  it('unsubscribes only after a click', async () => {
    leads.unsubscribe.mockResolvedValue()
    const wrapper = await mountAt(UnsubscribeView, '/unsubscribe?lead=l1&token=t1')

    expect(leads.unsubscribe).not.toHaveBeenCalled()
    await wrapper.get('button').trigger('click')
    await flushPromises()

    expect(leads.unsubscribe).toHaveBeenCalledWith('l1', 't1')
    expect(wrapper.find('[data-testid=done]').exists()).toBe(true)
  })

  it('lists leads for admins and exports them', async () => {
    leads.fetchLeads.mockResolvedValue({
      items: [
        {
          id: 'l1',
          name: 'Ann Lee',
          email: 'ann@example.com',
          goal: 'Backend job',
          utm_source: 'linkedin',
          utm_medium: null,
          utm_campaign: 'winter',
          topic: 'programming',
          intent: 'ready',
          consent_at: '2026-12-10T10:00:00Z',
          followups_sent: 2,
          unsubscribed_at: null,
          created_at: '2026-12-10T10:00:00Z',
        },
      ],
      total: 1,
      page: 1,
      size: 20,
      pages: 1,
    })
    leads.downloadLeadsCsv.mockResolvedValue(new Blob(['a,b']))
    URL.createObjectURL = vi.fn<(blob: Blob) => string>(() => 'blob:x')
    URL.revokeObjectURL = vi.fn<(url: string) => void>()
    const wrapper = await mountAt(AdminLeadsView, '/admin/leads')

    const row = wrapper.get('[data-testid=lead-row]').text()
    expect(row).toContain('linkedin / winter')
    expect(row).toContain('2 / 3')
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Export CSV')!
      .trigger('click')
    await flushPromises()
    expect(leads.downloadLeadsCsv).toHaveBeenCalledOnce()
  })
})
