import { flushPromises, mount } from '@vue/test-utils'
import { beforeAll, describe, expect, it } from 'vitest'

import SelectField from '../SelectField.vue'

const OPTIONS = [
  { value: '', label: 'Any rating' },
  { value: '4', label: '4 and up' },
]

async function choose(modelValue: string, index: number) {
  const wrapper = mount(SelectField, {
    props: { modelValue, options: OPTIONS, label: 'Rating' },
    attachTo: document.body,
  })
  const before = wrapper.get('[role=combobox]').text()
  await wrapper.get('[role=combobox]').trigger('keydown', { key: 'Enter' })
  await flushPromises()
  const options = [...document.querySelectorAll<HTMLElement>('[role=option]')]
  const labels = options.map((o) => o.textContent.trim())
  options[index]!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }))
  await flushPromises()
  const emitted = wrapper.emitted('update:modelValue')
  wrapper.unmount()
  return { before, labels, emitted }
}

describe('SelectMenu', () => {
  beforeAll(() => {
    // Not in jsdom, and the menu calls it for the highlighted option.
    Element.prototype.scrollIntoView ??= () => undefined
  })

  it('opens from the keyboard and gives back the chosen value', async () => {
    const { before, labels, emitted } = await choose('', 1)

    expect(before).toBe('Any rating')
    expect(labels).toEqual(['Any rating', '4 and up'])
    expect(emitted).toEqual([['4']])
  })

  it('turns the "Any" option back into an empty string', async () => {
    expect((await choose('4', 0)).emitted).toEqual([['']])
  })
})
