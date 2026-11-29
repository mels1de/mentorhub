import type { components } from './schema'
import { http } from './http'

type Schemas = components['schemas']

export type Skill = Schemas['SkillRead']
export type SkillCategory = Schemas['SkillCategory']
export type SkillCreate = Schemas['SkillCreate']
export type SkillUpdate = Schemas['SkillUpdate']
export type SkillPage = Schemas['Page_SkillRead_']

export interface SkillFilters {
  page: number
  size: number
  q?: string
  category?: SkillCategory
  include_archived?: boolean
}

export async function fetchSkills(params: SkillFilters, signal?: AbortSignal): Promise<SkillPage> {
  return (await http.get<SkillPage>('/skills', { params, signal })).data
}

export async function createSkill(body: SkillCreate): Promise<Skill> {
  return (await http.post<Skill>('/skills', body)).data
}

export async function updateSkill(id: string, body: SkillUpdate): Promise<Skill> {
  return (await http.patch<Skill>(`/skills/${id}`, body)).data
}

export async function archiveSkill(id: string): Promise<void> {
  await http.delete(`/skills/${id}`)
}

const MAX_PAGE_SIZE = 100

export async function fetchAllSkills(): Promise<Skill[]> {
  const first = await fetchSkills({ page: 1, size: MAX_PAGE_SIZE })
  const items = [...first.items]
  for (let page = 2; page <= first.pages; page++) {
    items.push(...(await fetchSkills({ page, size: MAX_PAGE_SIZE })).items)
  }
  return items
}
