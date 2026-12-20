import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { defineComponent, h, ref } from 'vue'

import { pageTitle, usePageTitle } from '../usePageTitle'

describe('page titles', () => {
  it('adds the app name, or is the app name alone', () => {
    expect(pageTitle('My bookings')).toBe('My bookings · MentorHub')
    expect(pageTitle(undefined)).toBe('MentorHub')
  })

  it('names the tab after loaded data and keeps the route title until then', async () => {
    document.title = 'Mentor · MentorHub'
    const name = ref<string | undefined>()
    mount(
      defineComponent({
        setup() {
          usePageTitle(() => name.value)
          return () => h('div')
        },
      }),
    )
    expect(document.title).toBe('Mentor · MentorHub')

    name.value = 'Olena Kovalenko'
    await Promise.resolve()
    expect(document.title).toBe('Olena Kovalenko · MentorHub')
  })
})
