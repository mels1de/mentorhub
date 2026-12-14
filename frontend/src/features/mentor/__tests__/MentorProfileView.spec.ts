import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { flushPromises, mount } from '@vue/test-utils'
import { AxiosError, type AxiosResponse } from 'axios'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as availabilityApi from '@/api/availability'
import * as mentorsApi from '@/api/mentors'
import * as skillsApi from '@/api/skills'
import { useAuthStore } from '@/stores/auth'

import MentorProfileView from '../MentorProfileView.vue'

vi.mock('@/api/availability')
vi.mock('@/api/mentors')
vi.mock('@/api/skills')
const mentors = vi.mocked(mentorsApi)
const skills = vi.mocked(skillsApi)
const availability = vi.mocked(availabilityApi)

const python: skillsApi.Skill = {
  id: 's1',
  name: 'Python',
  slug: 'python',
  category: 'language',
  is_active: true,
  created_at: '2026-11-29T10:00:00Z',
}

const profile: mentorsApi.OwnMentor = {
  id: 'm1',
  display_name: 'Olena K.',
  headline: 'Python engineer',
  bio: 'Hello',
  hourly_rate: '45.50',
  years_of_experience: 8,
  rating_avg: null,
  reviews_count: 0,
  skills: [python],
  created_at: '2026-11-29T10:00:00Z',
  avatar_url: null,
  is_published: false,
}

function problem(status: number, body: object): AxiosError {
  const response = { status, data: body, headers: {} } as AxiosResponse
  return new AxiosError('fail', String(status), undefined, undefined, response)
}

async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 20))
  await flushPromises()
}

async function mountView({ verified = true } = {}) {
  setActivePinia(createPinia())
  useAuthStore().user = {
    id: 'u1',
    email: 'mentor@example.com',
    role: 'mentor',
    is_active: true,
    is_email_verified: verified,
    is_2fa_enabled: false,
    created_at: '2026-11-29T10:00:00Z',
  }
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(MentorProfileView, {
    global: { plugins: [[VueQueryPlugin, { queryClient }]] },
  })
  await settle()
  const button = (text: string) => wrapper.findAll('button').find((b) => b.text() === text)!
  return { wrapper, button }
}

type Wrapper = Awaited<ReturnType<typeof mountView>>['wrapper']

async function chooseFile(wrapper: Wrapper, file: File): Promise<void> {
  const input = wrapper.get('input[type=file]')
  Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
  await input.trigger('change')
  await settle()
}

describe('MentorProfileView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    mentors.fetchOwnMentor.mockResolvedValue(profile)
    skills.fetchAllSkills.mockResolvedValue([python])
    availability.fetchOwnAvailability.mockResolvedValue({
      timezone: 'Europe/Kyiv',
      weekly: [{ weekday: 0, start: '18:00', end: '21:00' }],
      overrides: [],
    })
  })

  it('starts with an empty form when there is no profile yet', async () => {
    mentors.fetchOwnMentor.mockRejectedValue(problem(404, { code: 'mentor_not_found' }))
    const { wrapper } = await mountView()

    expect(wrapper.text()).toContain('Save your profile first')
    expect(wrapper.find('input[type=file]').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('Weekly hours')
    expect(availability.fetchOwnAvailability).not.toHaveBeenCalled()
  })

  it('shows the hours editors once the profile exists', async () => {
    const { wrapper } = await mountView()

    expect(wrapper.text()).toContain('Weekly hours')
    expect(wrapper.text()).toContain('Days off and special hours')
  })

  it('shows other load errors', async () => {
    mentors.fetchOwnMentor.mockRejectedValue(problem(500, {}))
    const { wrapper } = await mountView()

    expect(wrapper.get('[role=alert]').text()).toContain('Something went wrong')
  })

  it('creates the profile and sends the price as a string', async () => {
    mentors.fetchOwnMentor.mockRejectedValue(problem(404, { code: 'mentor_not_found' }))
    mentors.saveOwnMentor.mockResolvedValue(profile)
    const { wrapper } = await mountView()

    const [name, headline, rate, years] = wrapper.findAll('input:not([type=checkbox])')
    await name!.setValue('Olena K.')
    await headline!.setValue('Python engineer')
    await wrapper.get('textarea').setValue('Hello')
    await rate!.setValue('45.50')
    await years!.setValue('8')
    await wrapper.get('input[type=checkbox]').setValue(true)
    await wrapper.get('form').trigger('submit')
    await settle()

    expect(mentors.saveOwnMentor.mock.calls[0]![0]).toEqual({
      location: null,
      display_name: 'Olena K.',
      headline: 'Python engineer',
      bio: 'Hello',
      hourly_rate: '45.50',
      years_of_experience: 8,
      skill_ids: ['s1'],
    })
    expect(wrapper.text()).toContain('Profile saved.')
    expect(wrapper.get('[data-testid=publish-status]').text()).toBe('Draft')
  })

  it('validates before calling the API', async () => {
    const { wrapper } = await mountView()

    const inputs = wrapper.findAll('form input:not([type=checkbox])')
    await inputs[2]!.setValue('45,50')
    await wrapper.get('input[type=checkbox]').setValue(false)
    await wrapper.get('form').trigger('submit')
    await settle()

    expect(wrapper.text()).toContain('Enter a price like 45 or 45.50.')
    expect(wrapper.text()).toContain('Choose at least one skill.')
    expect(mentors.saveOwnMentor).not.toHaveBeenCalled()
  })

  it('publishes a draft', async () => {
    mentors.setPublished.mockResolvedValue({ ...profile, is_published: true })
    const { wrapper, button } = await mountView()

    await button('Publish').trigger('click')
    await settle()

    expect(mentors.setPublished.mock.calls[0]![0]).toBe(true)
    expect(wrapper.get('[data-testid=publish-status]').text()).toBe('Public')
  })

  it('does not offer publishing until the email is confirmed', async () => {
    const { wrapper, button } = await mountView({ verified: false })

    expect(button('Publish').attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('Confirm your email to publish it.')
  })

  it('uploads a photo and shows it', async () => {
    mentors.uploadAvatar.mockResolvedValue({ ...profile, avatar_url: 'https://s3.test/a.png' })
    const { wrapper } = await mountView()

    await chooseFile(wrapper, new File(['x'], 'a.png', { type: 'image/png' }))

    expect(mentors.uploadAvatar).toHaveBeenCalledOnce()
    expect(wrapper.get('img').attributes('src')).toBe('https://s3.test/a.png')
  })

  it.each([
    [new File(['x'], 'a.svg', { type: 'image/svg+xml' }), 'Choose a JPEG, PNG or WebP image.'],
    [new File([], 'a.png', { type: 'image/png' }), 'This file is empty.'],
    [
      new File([new Uint8Array(2 * 1024 * 1024 + 1)], 'a.png', { type: 'image/png' }),
      'The image must be 2 MB or smaller.',
    ],
  ])('rejects an unsuitable file before uploading', async (file, message) => {
    const { wrapper } = await mountView()

    await chooseFile(wrapper, file)

    expect(wrapper.get('[role=alert]').text()).toBe(message)
    expect(mentors.uploadAvatar).not.toHaveBeenCalled()
  })

  it('shows why the server refused the photo', async () => {
    mentors.uploadAvatar.mockRejectedValue(
      problem(422, { code: 'invalid_avatar', detail: 'Upload a JPEG, PNG or WebP image.' }),
    )
    const { wrapper } = await mountView()

    await chooseFile(wrapper, new File(['x'], 'a.png', { type: 'image/png' }))

    expect(wrapper.get('[role=alert]').text()).toBe('Upload a JPEG, PNG or WebP image.')
  })
})
