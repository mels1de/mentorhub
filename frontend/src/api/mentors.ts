import axios from 'axios'

import type { components } from './schema'
import { http } from './http'

type Schemas = components['schemas']

export type OwnMentor = Schemas['OwnMentorRead']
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
