import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { CaptchaConfig } from '@/api/captcha'

const fetchCaptchaConfig = vi.hoisted(() => vi.fn<() => Promise<CaptchaConfig>>())
vi.mock('@/api/captcha', () => ({ fetchCaptchaConfig }))

const scripts = () => [...document.head.querySelectorAll('script')]

/** jsdom doesn't fetch scripts: report the outcome as the browser would. */
function settleScripts(event: 'load' | 'error'): void {
  vi.spyOn(document.head, 'append').mockImplementation((...nodes) => {
    for (const node of nodes) {
      document.head.appendChild(node as Node)
      queueMicrotask(() => (node as Node).dispatchEvent(new Event(event)))
    }
  })
}

// The module remembers the loaded script, so each test gets a fresh copy.
async function freshCaptcha() {
  vi.resetModules()
  return import('../captcha')
}

describe('captchaHeaders', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    fetchCaptchaConfig.mockReset()
    document.head.innerHTML = ''
    document.body.innerHTML = ''
    delete window.grecaptcha
    delete window.turnstile
  })

  it('sends nothing and loads nothing when the captcha is disabled', async () => {
    fetchCaptchaConfig.mockResolvedValue({ provider: 'disabled', site_key: null })
    const { captchaHeaders } = await freshCaptcha()

    expect(await captchaHeaders('login')).toEqual({})
    expect(scripts()).toHaveLength(0)
  })

  it('asks reCAPTCHA for a new token each time but loads the script once', async () => {
    fetchCaptchaConfig.mockResolvedValue({ provider: 'recaptcha', site_key: 'key' })
    settleScripts('load')
    let issued = 0
    const execute = vi.fn<(key: string, options: { action: string }) => Promise<string>>(
      async () => `token-${++issued}`,
    )
    window.grecaptcha = { ready: (callback) => callback(), execute }
    const { captchaHeaders } = await freshCaptcha()

    expect(await captchaHeaders('register')).toEqual({ 'X-Captcha-Token': 'token-1' })
    expect(await captchaHeaders('login')).toEqual({ 'X-Captcha-Token': 'token-2' })
    expect(execute.mock.calls).toEqual([
      ['key', { action: 'register' }],
      ['key', { action: 'login' }],
    ])
    expect(scripts()).toHaveLength(1)
  })

  it('renders a Turnstile widget for the action and cleans it up', async () => {
    fetchCaptchaConfig.mockResolvedValue({ provider: 'turnstile', site_key: 'key' })
    settleScripts('load')
    const remove = vi.fn<(id: string) => void>()
    window.turnstile = {
      render: (_, options) => {
        queueMicrotask(() => options.callback(`for-${options.action}`))
        return 'w1'
      },
      remove,
    }
    const { captchaHeaders } = await freshCaptcha()

    expect(await captchaHeaders('lead')).toEqual({ 'X-Captcha-Token': 'for-lead' })
    expect(remove).toHaveBeenCalledWith('w1')
    expect(document.body.children).toHaveLength(0)
  })

  it('lets the request go without a token when the script is blocked, then retries', async () => {
    fetchCaptchaConfig.mockResolvedValue({ provider: 'recaptcha', site_key: 'key' })
    settleScripts('error')
    const { captchaHeaders } = await freshCaptcha()

    expect(await captchaHeaders('login')).toEqual({})
    expect(await captchaHeaders('login')).toEqual({})
    expect(fetchCaptchaConfig).toHaveBeenCalledTimes(2)
  })
})
