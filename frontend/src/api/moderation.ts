import type { components } from './schema'
import { http } from './http'

type Schemas = components['schemas']

export type ModeratedReview = Schemas['ReviewAdminRead']
export type Moderation = Schemas['Moderation']
export type ModeratedReviewPage = Schemas['Page_ReviewAdminRead_']
export type Decision = Schemas['ModerationDecision']['moderation']

export async function fetchModeration(
  moderation: Moderation,
  page: number,
): Promise<ModeratedReviewPage> {
  const params = { moderation, page, size: 20 }
  return (await http.get<ModeratedReviewPage>('/admin/reviews', { params })).data
}

export async function decideReview(id: string, moderation: Decision): Promise<ModeratedReview> {
  return (await http.put<ModeratedReview>(`/admin/reviews/${id}/moderation`, { moderation })).data
}
