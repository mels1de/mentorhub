import { defineStore } from 'pinia'
import { ref } from 'vue'

/** Whether the push channel is up; while it is, nothing needs to poll. */
export const useRealtimeStore = defineStore('realtime', () => {
  const connected = ref(false)
  return { connected }
})
