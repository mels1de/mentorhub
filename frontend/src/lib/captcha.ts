import { fetchCaptchaConfig, type CaptchaConfig } from '@/api/captcha'

export type CaptchaAction = 'register' | 'login' | 'lead'

interface Recaptcha {
  ready(callback: () => void): void
  execute(siteKey: string, options: { action: string }): Promise<string>
}

interface Turnstile {
  render(
    container: HTMLElement,
    options: {
      sitekey: string
      action: string
      appearance: 'interaction-only'
      callback: (token: string) => void
      'error-callback': (code: string) => void
    },
  ): string
  remove(widgetId: string): void
}

declare global {
  interface Window {
    grecaptcha?: Recaptcha
    turnstile?: Turnstile
  }
}

const SCRIPT_TIMEOUT_MS = 10_000

let ready: Promise<CaptchaConfig> | null = null

/** Loads the provider's script once. Call it when a form opens, so submitting doesn't wait. */
export function prepareCaptcha(): Promise<CaptchaConfig> {
  ready ??= load().catch((error: unknown) => {
    ready = null
    throw error
  })
  return ready
}

/**
 * Headers for one protected request. Tokens are single-use, so every request needs its own.
 * Without a token (script blocked, offline) the request still goes out: the API decides and
 * explains the refusal.
 */
export async function captchaHeaders(action: CaptchaAction): Promise<Record<string, string>> {
  try {
    const config = await prepareCaptcha()
    if (config.provider === 'disabled' || !config.site_key) return {}
    const token =
      config.provider === 'recaptcha'
        ? await recaptchaToken(config.site_key, action)
        : await turnstileToken(config.site_key, action)
    return { 'X-Captcha-Token': token }
  } catch {
    return {}
  }
}

async function load(): Promise<CaptchaConfig> {
  const config = await fetchCaptchaConfig()
  if (config.provider === 'recaptcha') {
    const key = encodeURIComponent(config.site_key ?? '')
    await loadScript(`https://www.google.com/recaptcha/api.js?render=${key}`)
  } else if (config.provider === 'turnstile') {
    await loadScript('https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit')
  }
  return config
}

function loadScript(src: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script')
    const fail = () => {
      clearTimeout(timer)
      script.remove()
      reject(new Error('The captcha script did not load'))
    }
    const timer = setTimeout(fail, SCRIPT_TIMEOUT_MS)
    script.src = src
    script.async = true
    script.onerror = fail
    script.onload = () => {
      clearTimeout(timer)
      resolve()
    }
    document.head.append(script)
  })
}

function recaptchaToken(siteKey: string, action: CaptchaAction): Promise<string> {
  return new Promise((resolve, reject) => {
    const { grecaptcha } = window
    if (!grecaptcha) return reject(new Error('reCAPTCHA is not available'))
    grecaptcha.ready(() => grecaptcha.execute(siteKey, { action }).then(resolve, reject))
  })
}

/** Usually invisible; Cloudflare shows the widget only to visitors it wants to check. */
async function turnstileToken(siteKey: string, action: CaptchaAction): Promise<string> {
  const { turnstile } = window
  if (!turnstile) throw new Error('Turnstile is not available')
  const container = document.createElement('div')
  container.className = 'fixed right-4 bottom-4 z-50'
  document.body.append(container)
  let widgetId: string | undefined
  try {
    return await new Promise<string>((resolve, reject) => {
      widgetId = turnstile.render(container, {
        sitekey: siteKey,
        action,
        appearance: 'interaction-only',
        callback: resolve,
        'error-callback': (code) => reject(new Error(`Turnstile error ${code}`)),
      })
    })
  } finally {
    if (widgetId) turnstile.remove(widgetId)
    container.remove()
  }
}
