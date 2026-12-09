import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, type MaybeRefOrGetter, toValue } from 'vue'

import {
  clearOverrides,
  fetchOwnAvailability,
  saveWeeklySchedule,
  setOverrides,
  type Availability,
} from '@/api/availability'
import { useAuthStore } from '@/stores/auth'

/** `enabled`: the schedule exists only once the mentor profile does. */
export function useOwnAvailability(enabled: MaybeRefOrGetter<boolean>) {
  const auth = useAuthStore()
  const queryClient = useQueryClient()
  const queryKey = computed(() => ['availability', 'own', auth.user?.id])

  const onSuccess = (saved: Availability) => queryClient.setQueryData(queryKey.value, saved)

  return {
    availability: useQuery({
      queryKey,
      queryFn: fetchOwnAvailability,
      enabled: () => toValue(enabled),
    }),
    saveWeekly: useMutation({ mutationFn: saveWeeklySchedule, onSuccess }),
    setOverrides: useMutation({ mutationFn: setOverrides, onSuccess }),
    clearOverrides: useMutation({ mutationFn: clearOverrides, onSuccess }),
  }
}
