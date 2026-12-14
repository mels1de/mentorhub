import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import WeeklySessions from '../WeeklySessions.vue'

const open = (counts: number[]) =>
  mount(WeeklySessions, {
    props: {
      amountLabel: 'agreed',
      weeks: counts.map((sessions, n) => ({
        start: `2026-11-${String(2 + n * 7).padStart(2, '0')}`,
        sessions,
        amount: String(sessions * 50),
      })),
    },
  })

describe('WeeklySessions', () => {
  it('names every column and shows the details on focus', async () => {
    const wrapper = open([0, 1, 7])
    const columns = wrapper.findAll('[data-testid=week]')

    expect(wrapper.text()).toContain('8 in the last 3 weeks')
    expect(columns.map((c) => c.attributes('aria-label'))).toEqual([
      'Week of 2 Nov: 0 sessions, $0 agreed',
      'Week of 9 Nov: 1 session, $50 agreed',
      'Week of 16 Nov: 7 sessions, $350 agreed',
    ])
    // The axis ends at 8, so seven sessions are 87.5 % of the height.
    expect(columns[2]!.get('span').attributes('style')).toContain('height: 87.5%')

    await columns[2]!.trigger('focus')
    expect(columns[2]!.text()).toContain('$350 agreed')
  })

  it('says so when there is nothing to draw', () => {
    const wrapper = open([0, 0])

    expect(wrapper.find('[data-testid=no-data]').exists()).toBe(true)
    expect(wrapper.find('[data-testid=week]').exists()).toBe(false)
  })
})
