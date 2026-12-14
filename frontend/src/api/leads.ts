import { captchaHeaders } from '@/lib/captcha'

import type { components } from './schema'
import { http } from './http'

type Schemas = components['schemas']

export type LeadCreate = Schemas['LeadCreate']
export type Lead = Schemas['LeadRead']
export type LeadPage = Schemas['Page_LeadRead_']

export async function submitLead(body: LeadCreate): Promise<void> {
  await http.post('/leads', body, { headers: await captchaHeaders('lead') })
}

export async function unsubscribe(lead: string, token: string): Promise<void> {
  await http.post('/leads/unsubscribe', { lead, token })
}

export type Intent = NonNullable<Lead['intent']>

export async function fetchLeads(
  page: number,
  size: number,
  q?: string,
  intent?: Intent,
): Promise<LeadPage> {
  const params = { page, size, q, intent }
  return (await http.get<LeadPage>('/admin/leads', { params })).data
}

/** Downloads through axios: a plain link can't carry the Authorization header. */
export async function downloadLeadsCsv(): Promise<Blob> {
  return (await http.get<Blob>('/admin/leads/export.csv', { responseType: 'blob' })).data
}
