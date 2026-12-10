import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { MAILBOX_URL } from '@/lib/devTools'

import DevMailboxHint from '../DevMailboxHint.vue'
import DevToolsList from '../DevToolsList.vue'

describe('dev tools links', () => {
  it('point to the local mailbox in development', () => {
    const hint = mount(DevMailboxHint)

    expect(hint.get('a').attributes('href')).toBe(MAILBOX_URL)
    expect(hint.get('a').attributes('target')).toBe('_blank')
  })

  it('list every helper service in development', () => {
    const links = mount(DevToolsList)
      .findAll('a')
      .map((a) => a.attributes('href'))

    expect(links).toContain('http://localhost:18000/docs')
    expect(links).toContain(MAILBOX_URL)
  })
})
