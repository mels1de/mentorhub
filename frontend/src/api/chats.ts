import type { components } from './schema'
import { http } from './http'

type Schemas = components['schemas']

export type Chat = Schemas['ChatRead']
export type ChatMessage = Schemas['ChatMessageRead']
export type ChatOpen = Schemas['ChatOpen']
export type ChatPage = Schemas['CursorPage_ChatRead_']
export type ChatMessagePage = Schemas['CursorPage_ChatMessageRead_']

export async function openChat(body: ChatOpen): Promise<Chat> {
  return (await http.post<Chat>('/chats', body)).data
}

export async function fetchChats(cursor?: string): Promise<ChatPage> {
  const params = { limit: 30, ...(cursor ? { cursor } : {}) }
  return (await http.get<ChatPage>('/chats', { params })).data
}

export async function fetchChat(id: string): Promise<Chat> {
  return (await http.get<Chat>(`/chats/${id}`)).data
}

/** Newest first: the first page is the bottom of the conversation. */
export async function fetchMessages(id: string, cursor?: string): Promise<ChatMessagePage> {
  const params = { limit: 30, ...(cursor ? { cursor } : {}) }
  return (await http.get<ChatMessagePage>(`/chats/${id}/messages`, { params })).data
}

export async function sendMessage(id: string, body: string): Promise<ChatMessage> {
  return (await http.post<ChatMessage>(`/chats/${id}/messages`, { body })).data
}

export async function markChatRead(id: string): Promise<void> {
  await http.put(`/chats/${id}/read`)
}

export async function fetchChatUnread(): Promise<number> {
  return (await http.get<Schemas['ChatUnread']>('/chats/unread')).data.count
}
