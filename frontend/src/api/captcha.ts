import type { components } from './schema'
import { http } from './http'

export type CaptchaConfig = components['schemas']['CaptchaConfigRead']

export async function fetchCaptchaConfig(): Promise<CaptchaConfig> {
  return (await http.get<CaptchaConfig>('/captcha/config')).data
}
