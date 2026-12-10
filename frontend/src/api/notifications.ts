import type { components } from './schema'
import { http } from './http'

type Schemas = components['schemas']

export type Notification = Schemas['NotificationRead']
export type NotificationPage = Schemas['CursorPage_NotificationRead_']

export async function fetchNotifications(cursor?: string): Promise<NotificationPage> {
  const params = { limit: 20, ...(cursor ? { cursor } : {}) }
  return (await http.get<NotificationPage>('/notifications', { params })).data
}

export async function fetchUnreadCount(): Promise<number> {
  return (await http.get<Schemas['UnreadCount']>('/notifications/unread-count')).data.count
}

export async function markRead(id: string): Promise<void> {
  await http.post(`/notifications/${id}/read`)
}

export async function markAllRead(): Promise<number> {
  return (await http.post<Schemas['MarkedRead']>('/notifications/read-all')).data.marked
}
