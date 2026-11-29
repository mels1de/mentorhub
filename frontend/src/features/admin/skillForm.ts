import { z } from 'zod'

import type { SkillCategory } from '@/api/skills'

// A Record, so a category added on the server fails the type-check until it is labelled here.
export const CATEGORY_LABELS: Record<SkillCategory, string> = {
  language: 'Language',
  frontend: 'Frontend',
  backend: 'Backend',
  mobile: 'Mobile',
  data: 'Data',
  ai_ml: 'AI / ML',
  devops: 'DevOps',
  design: 'Design',
  management: 'Management',
  soft_skills: 'Soft skills',
  other: 'Other',
}

const categories = Object.keys(CATEGORY_LABELS) as SkillCategory[]

export const CATEGORY_OPTIONS = categories.map((value) => ({
  value,
  label: CATEGORY_LABELS[value],
}))

// Mirrors backend/app/modules/skills/schemas.py.
export const skillSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, 'Enter a name.')
    .max(64, 'At most 64 characters.')
    .regex(/^[A-Za-z0-9 .+#/&()'-]*$/, "Use Latin letters, digits and . + # / & ( ) ' -")
    .regex(/[A-Za-z0-9]/, 'Include at least one letter or digit.'),
  category: z.enum(categories),
})
