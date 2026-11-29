import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import type { Ref } from 'vue'

import {
  archiveSkill,
  createSkill,
  fetchSkills,
  updateSkill,
  type SkillFilters,
  type SkillUpdate,
} from '@/api/skills'

export const SKILLS_PAGE_SIZE = 20

export function useSkillsPage(filters: Ref<SkillFilters>) {
  return useQuery({
    queryKey: ['skills', filters],
    queryFn: ({ signal }) => fetchSkills(filters.value, signal),
    placeholderData: keepPreviousData,
  })
}

export function useSkillMutations() {
  const queryClient = useQueryClient()
  const onSuccess = () => queryClient.invalidateQueries({ queryKey: ['skills'] })

  return {
    create: useMutation({ mutationFn: createSkill, onSuccess }),
    update: useMutation({
      mutationFn: ({ id, body }: { id: string; body: SkillUpdate }) => updateSkill(id, body),
      onSuccess,
    }),
    archive: useMutation({ mutationFn: archiveSkill, onSuccess }),
  }
}
