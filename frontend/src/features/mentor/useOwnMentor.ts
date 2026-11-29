import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed } from 'vue'

import {
  fetchOwnMentor,
  removeAvatar,
  saveOwnMentor,
  setPublished,
  uploadAvatar,
  type OwnMentor,
} from '@/api/mentors'
import { toProblem } from '@/api/problem'
import { fetchAllSkills } from '@/api/skills'
import { useAuthStore } from '@/stores/auth'

export function useOwnMentor() {
  const auth = useAuthStore()
  const queryClient = useQueryClient()
  // The user id keeps one account's profile out of another's after a switch.
  const queryKey = computed(() => ['mentor', 'own', auth.user?.id])

  const profile = useQuery({
    queryKey,
    queryFn: async (): Promise<OwnMentor | null> => {
      try {
        return await fetchOwnMentor()
      } catch (error) {
        // No profile yet is a normal state, not an error.
        if (toProblem(error).code === 'mentor_not_found') return null
        throw error
      }
    },
  })

  const onSuccess = (saved: OwnMentor) => queryClient.setQueryData(queryKey.value, saved)

  return {
    profile,
    save: useMutation({ mutationFn: saveOwnMentor, onSuccess }),
    publish: useMutation({ mutationFn: setPublished, onSuccess }),
    upload: useMutation({ mutationFn: uploadAvatar, onSuccess }),
    remove: useMutation({
      mutationFn: removeAvatar,
      onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKey.value }),
    }),
  }
}

export function useAllSkills() {
  return useQuery({ queryKey: ['skills', 'all'], queryFn: fetchAllSkills })
}
