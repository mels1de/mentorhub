import { http } from './http'
import type { components } from './schema'

type Schemas = components['schemas']

export type WeekStats = Schemas['WeekStats']
export type SessionStats = Schemas['SessionStats']
export type PlatformStats = Schemas['PlatformStats']
export type MentorDashboard = Schemas['MentorDashboard']
export type AdminDashboard = Schemas['AdminDashboard']

export async function fetchPlatformStats(): Promise<PlatformStats> {
  return (await http.get<PlatformStats>('/dashboard/platform')).data
}

export async function fetchMenteeDashboard(): Promise<SessionStats> {
  return (await http.get<SessionStats>('/dashboard/mentee')).data
}

export async function fetchMentorDashboard(): Promise<MentorDashboard> {
  return (await http.get<MentorDashboard>('/dashboard/mentor')).data
}

export async function fetchAdminDashboard(): Promise<AdminDashboard> {
  return (await http.get<AdminDashboard>('/dashboard/admin')).data
}
