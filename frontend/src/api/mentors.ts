import axios from 'axios'

import type { components, operations } from './schema'
import { http } from './http'

type Schemas = components['schemas']

export type OwnMentor = Schemas['OwnMentorRead']
export type Mentor = Schemas['MentorRead']
export type MentorCard = Schemas['MentorCard']
export type MentorPage = Schemas['Page_MentorCard_']
export type MentorSort = Schemas['MentorSort']
export type SkillsMode = Schemas['SkillsMode']
export type Review = Schemas['ReviewRead']
export type ReviewPage = Schemas['CursorPage_ReviewRead_']
export type MentorSearch = NonNullable<
  operations['search_mentors_api_v1_mentors_get']['parameters']['query']
>
export type MentorFilters = NonNullable<
  operations['mentors_on_map_api_v1_mentors_map_get']['parameters']['query']
>
export type MapPoint = Schemas['MapPoint']
export type MapPoints = Schemas['MapPoints']
export type MentorLocation = Schemas['MentorLocation']
export type MentorProfileWrite = Schemas['MentorProfileWrite']
export type ImageType = Schemas['ImageType']
type AvatarUpload = Schemas['AvatarUpload']

const UPLOAD_TIMEOUT_MS = 60_000

export async function fetchOwnMentor(): Promise<OwnMentor> {
  return (await http.get<OwnMentor>('/mentors/me')).data
}

export async function saveOwnMentor(body: MentorProfileWrite): Promise<OwnMentor> {
  return (await http.put<OwnMentor>('/mentors/me', body)).data
}

export async function setPublished(published: boolean): Promise<OwnMentor> {
  return (await http.post<OwnMentor>(`/mentors/me/${published ? 'publish' : 'unpublish'}`)).data
}

export async function uploadAvatar(file: File): Promise<OwnMentor> {
  const { data: upload } = await http.post<AvatarUpload>('/mentors/me/avatar/upload', {
    content_type: file.type,
    content_length: file.size,
  })
  // Plain axios: the access token must not be sent to storage.
  await axios.put(upload.url, file, { headers: upload.headers, timeout: UPLOAD_TIMEOUT_MS })
  return (await http.put<OwnMentor>('/mentors/me/avatar', { upload_id: upload.upload_id })).data
}

export async function removeAvatar(): Promise<void> {
  await http.delete('/mentors/me/avatar')
}

export async function searchMentors(
  params: MentorSearch,
  signal?: AbortSignal,
): Promise<MentorPage> {
  // FastAPI reads lists as repeated keys (skill_ids=a&skill_ids=b), not skill_ids[]=a.
  const config = { params, signal, paramsSerializer: { indexes: null } }
  return (await http.get<MentorPage>('/mentors', config)).data
}

export async function fetchMapPoints(
  params: MentorFilters,
  signal?: AbortSignal,
): Promise<MapPoints> {
  const config = { params, signal, paramsSerializer: { indexes: null } }
  return (await http.get<MapPoints>('/mentors/map', config)).data
}

export async function fetchMentor(id: string): Promise<Mentor> {
  return (await http.get<Mentor>(`/mentors/${id}`)).data
}

export async function fetchReviews(id: string, cursor?: string): Promise<ReviewPage> {
  const params = { limit: 10, ...(cursor ? { cursor } : {}) }
  return (await http.get<ReviewPage>(`/mentors/${id}/reviews`, { params })).data
}
