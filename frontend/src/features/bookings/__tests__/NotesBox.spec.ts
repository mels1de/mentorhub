import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/notes'

import NotesBox from '../NotesBox.vue'

vi.mock('@/api/notes')
const mocked = vi.mocked(api)

const notes = (extra: Partial<api.SessionNotes> = {}): api.SessionNotes => ({
  booking_id: 'b1',
  notes: 'CV is too long, cut it to one page',
  status: 'ready',
  summary: 'You talked about your CV.',
  action_items: ['Cut the CV', 'Add a README'],
  shared_at: null,
  ...extra,
})

async function open(isMentor: boolean) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(NotesBox, {
    props: { bookingId: 'b1', isMentor },
    global: { plugins: [[VueQueryPlugin, { queryClient }]] },
  })
  await flushPromises()
  return wrapper
}

describe('NotesBox', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  it('takes notes, opens the draft for checking and shares the edited text', async () => {
    mocked.fetchNotes.mockResolvedValueOnce(null)
    mocked.saveNotes.mockResolvedValue(
      notes({ status: 'pending', summary: null, action_items: [] }),
    )
    const wrapper = await open(true)
    await wrapper.get('button').trigger('click')
    await wrapper.get('textarea').setValue('short')
    await wrapper.get('form').trigger('submit')
    expect(wrapper.text()).toContain('at least 20 characters')

    await wrapper.get('textarea').setValue('CV is too long, cut it to one page')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.text()).toContain('Writing a summary')

    mocked.fetchNotes.mockResolvedValue(notes())
    await vi.advanceTimersByTimeAsync(2100)
    await flushPromises()
    const [summary, tasks] = wrapper.findAll('textarea')
    expect(summary!.element.value).toBe('You talked about your CV.')
    await tasks!.setValue('Cut the CV\n\n  Send it  ')
    mocked.shareSummary.mockResolvedValue(notes({ shared_at: '2026-12-14T10:00:00Z' }))
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(mocked.shareSummary).toHaveBeenCalledWith('b1', {
      summary: 'You talked about your CV.',
      action_items: ['Cut the CV', 'Send it'],
    })
    expect(wrapper.text()).toContain('Session summary')
  })

  it('lets the mentor write the summary when the AI could not', async () => {
    mocked.fetchNotes.mockResolvedValue(
      notes({ status: 'failed', summary: null, action_items: [] }),
    )
    const wrapper = await open(true)
    expect(wrapper.text()).toContain('could not be written')
    await wrapper.get('button').trigger('click')
    await wrapper.get('form').trigger('submit')
    expect(wrapper.text()).toContain('Write a summary.')
    expect(mocked.shareSummary).not.toHaveBeenCalled()
  })

  it('shows the mentee a shared summary and nothing before that', async () => {
    mocked.fetchNotes.mockResolvedValueOnce(null)
    expect((await open(false)).find('[data-testid=notes-box]').exists()).toBe(false)

    mocked.fetchNotes.mockResolvedValueOnce(
      notes({ notes: null, shared_at: '2026-12-14T10:00:00Z' }),
    )
    const wrapper = await open(false)
    expect(wrapper.findAll('li').map((li) => li.text())).toEqual(['Cut the CV', 'Add a README'])
    expect(wrapper.find('button').exists()).toBe(false)
  })
})
