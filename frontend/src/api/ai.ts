import { http } from './http'
import type { components } from './schema'
import { postForEvents } from './stream'

export type MatchRequest = components['schemas']['MatchRequest']
export type MatchEvent =
  components['schemas']['MatchesFound'] | components['schemas']['MatchExplained']

export function streamMatches(
  request: MatchRequest,
  signal: AbortSignal,
): AsyncGenerator<MatchEvent> {
  return postForEvents<MatchEvent>('/ai/match', request, signal)
}

export type ChatRequest = components['schemas']['ChatRequest']
export type Conversation = components['schemas']['ConversationRead']
export type ConversationDetail = components['schemas']['ConversationDetail']
export type Turn = components['schemas']['TurnRead']
export type ChatEvent =
  | components['schemas']['AnswerDelta']
  | components['schemas']['AnswerDone']
  | components['schemas']['AnswerFailed']

export function streamAnswer(request: ChatRequest, signal: AbortSignal): AsyncGenerator<ChatEvent> {
  return postForEvents<ChatEvent>('/ai/chat', request, signal)
}

export async function fetchConversations(cursor?: string) {
  const { data } = await http.get<components['schemas']['CursorPage_ConversationRead_']>(
    '/ai/conversations',
    { params: { cursor, limit: 20 } },
  )
  return data
}

export async function fetchConversation(id: string): Promise<ConversationDetail> {
  return (await http.get<ConversationDetail>(`/ai/conversations/${id}`)).data
}

export async function deleteConversation(id: string): Promise<void> {
  await http.delete(`/ai/conversations/${id}`)
}

export type PlanRequest = components['schemas']['PlanRequest']
export type PlanSummary = components['schemas']['PlanSummary']
export type Plan = components['schemas']['PlanRead']

export async function requestPlan(request: PlanRequest): Promise<PlanSummary> {
  return (await http.post<PlanSummary>('/ai/plans', request)).data
}

export async function fetchPlans(cursor?: string) {
  const { data } = await http.get<components['schemas']['CursorPage_PlanSummary_']>('/ai/plans', {
    params: { cursor, limit: 10 },
  })
  return data
}

export async function fetchPlan(id: string): Promise<Plan> {
  return (await http.get<Plan>(`/ai/plans/${id}`)).data
}

export async function updateWeek(id: string, week: number, done: boolean): Promise<Plan> {
  return (await http.put<Plan>(`/ai/plans/${id}/weeks/${week}`, { done })).data
}

export async function deletePlan(id: string): Promise<void> {
  await http.delete(`/ai/plans/${id}`)
}
