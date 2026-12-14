import { z } from 'zod'

import type { ImageType } from '@/api/mentors'

// Mirrors backend/app/modules/mentors/schemas.py.
export const MAX_SKILLS = 15
export const MAX_AVATAR_BYTES = 2 * 1024 * 1024
export const AVATAR_TYPES: readonly ImageType[] = ['image/jpeg', 'image/png', 'image/webp']

const required = (max: number) =>
  z.string().trim().min(1, 'This field is required.').max(max, `At most ${max} characters.`)

export const profileSchema = z.object({
  location: z
    .object({
      city: z.string(),
      country: z.string().nullish(),
      lat: z.number(),
      lng: z.number(),
    })
    .nullable(),
  display_name: required(80),
  headline: required(120),
  bio: required(4000),
  // Strings on purpose: prices never go through a float.
  hourly_rate: z
    .string()
    .trim()
    .regex(/^\d{1,6}(\.\d{1,2})?$/, 'Enter a price like 45 or 45.50.'),
  years_of_experience: z
    .string()
    .trim()
    .regex(/^\d{1,2}$/, 'Enter whole years.')
    .refine((years) => Number(years) <= 60, 'At most 60 years.'),
  skill_ids: z
    .array(z.string())
    .min(1, 'Choose at least one skill.')
    .max(MAX_SKILLS, `Choose at most ${MAX_SKILLS} skills.`),
})

/** A message for the user, or null if the file can be uploaded. */
export function avatarProblem(file: File): string | null {
  if (!AVATAR_TYPES.some((type) => type === file.type)) return 'Choose a JPEG, PNG or WebP image.'
  if (file.size === 0) return 'This file is empty.'
  if (file.size > MAX_AVATAR_BYTES) return 'The image must be 2 MB or smaller.'
  return null
}
