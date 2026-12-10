import type { components } from './schema'
import { http } from './http'

export async function fetchTicket(): Promise<string> {
  return (await http.post<components['schemas']['Ticket']>('/realtime/ticket')).data.ticket
}

export function eventsUrl(ticket: string, location: Location = window.location): string {
  const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
  return `${scheme}://${location.host}/ws/events?ticket=${encodeURIComponent(ticket)}`
}
