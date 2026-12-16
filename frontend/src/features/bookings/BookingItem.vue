<script setup lang="ts">
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { actOnBooking, type Booking, type BookingAction } from '@/api/bookings'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import MessageButton from '@/features/chat/MessageButton.vue'

import { ACTION_LABELS, STATUS_STYLES, availableActions, type Viewer } from './actions'
import NotesBox from './NotesBox.vue'
import ReviewBox from './ReviewBox.vue'

const props = defineProps<{ booking: Booking; viewer: Viewer }>()
const queryClient = useQueryClient()

const actions = computed(() => availableActions(props.booking, props.viewer))
const askingReason = ref<BookingAction | null>(null)
const reason = ref('')
const error = ref<string | null>(null)

const act = useMutation({
  mutationFn: (action: BookingAction) =>
    actOnBooking(props.booking.id, action, reason.value.trim()),
  onSuccess: async () => {
    askingReason.value = null
    reason.value = ''
    error.value = null
    await queryClient.invalidateQueries({ queryKey: ['bookings'] })
  },
  onError: (e) => (error.value = toProblem(e).detail),
})

function run(action: BookingAction): void {
  // Cancelling or declining asks for an optional reason first.
  if ((action === 'cancel' || action === 'decline') && askingReason.value !== action) {
    askingReason.value = action
    return
  }
  act.mutate(action)
}

const start = computed(() => new Date(props.booking.start))
const when = computed(
  () =>
    `${start.value.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })}, ` +
    `${start.value.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}–` +
    new Date(props.booking.end).toLocaleTimeString('en-GB', {
      hour: '2-digit',
      minute: '2-digit',
    }),
)
</script>

<template>
  <article
    class="space-y-3 rounded-lg bg-white p-4 shadow-sm ring-1 ring-slate-200"
    data-testid="booking"
  >
    <div class="flex flex-wrap items-start justify-between gap-2">
      <div>
        <p class="font-medium">{{ when }}</p>
        <p class="text-sm text-slate-600">
          <template v-if="viewer === 'mentee'">
            with
            <RouterLink
              :to="{ name: 'mentor', params: { id: booking.mentor.id } }"
              class="text-indigo-700 hover:underline"
            >
              {{ booking.mentor.display_name }}
            </RouterLink>
          </template>
          <template v-else>Session with a mentee</template>
          · {{ booking.duration_minutes }} min · ${{ booking.price }}
        </p>
      </div>
      <span
        :class="[
          'rounded-full px-2.5 py-0.5 text-xs font-medium capitalize',
          STATUS_STYLES[booking.status],
        ]"
        data-testid="status"
      >
        {{ booking.status }}
      </span>
    </div>

    <p v-if="booking.note" class="text-sm text-slate-700">“{{ booking.note }}”</p>
    <p v-if="booking.status === 'cancelled'" class="text-sm text-slate-500">
      Cancelled by the {{ booking.cancelled_by
      }}<template v-if="booking.cancel_reason">: {{ booking.cancel_reason }}</template>
    </p>

    <AlertMessage v-if="error">{{ error }}</AlertMessage>
    <div v-if="askingReason" class="space-y-2">
      <input
        v-model="reason"
        maxlength="500"
        placeholder="Reason (optional, the other side will see it)"
        class="block w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
      />
    </div>
    <div class="flex flex-wrap gap-2">
      <BaseButton
        v-for="action in actions"
        :key="action"
        :variant="
          action === 'confirm' || action === 'complete'
            ? 'primary'
            : askingReason === action
              ? 'danger'
              : 'secondary'
        "
        :loading="act.isPending.value && act.variables.value === action"
        @click="run(action)"
      >
        {{ askingReason === action ? `${ACTION_LABELS[action]} booking` : ACTION_LABELS[action] }}
      </BaseButton>
      <MessageButton
        :target="{ booking_id: booking.id }"
        :label="viewer === 'mentor' ? 'Message the mentee' : 'Message the mentor'"
      />
    </div>

    <NotesBox
      v-if="booking.status === 'completed'"
      :booking-id="booking.id"
      :is-mentor="viewer === 'mentor'"
    />
    <ReviewBox
      v-if="booking.status === 'completed'"
      :booking-id="booking.id"
      :mentor-id="booking.mentor.id"
      :can-write="viewer === 'mentee'"
    />
  </article>
</template>
