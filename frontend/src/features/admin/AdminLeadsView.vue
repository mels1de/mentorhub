<script setup lang="ts">
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { computed, ref, watch } from 'vue'

import { downloadLeadsCsv, fetchLeads, type Intent } from '@/api/leads'
import { toProblem } from '@/api/problem'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import SelectMenu from '@/components/ui/SelectMenu.vue'

const SIZE = 20
const page = ref(1)
const search = ref('')
const q = ref('')
let timer: ReturnType<typeof setTimeout> | undefined
watch(search, (value) => {
  clearTimeout(timer)
  timer = setTimeout(() => {
    q.value = value.trim()
    page.value = 1
  }, 300)
})

const INTENTS: readonly { value: Intent | ''; label: string }[] = [
  { value: '', label: 'Any intent' },
  { value: 'ready', label: 'Ready to start' },
  { value: 'exploring', label: 'Exploring' },
  { value: 'unclear', label: 'Unclear' },
]
const INTENT_STYLES: Record<Intent, string> = {
  ready: 'bg-emerald-100 text-emerald-900',
  exploring: 'bg-indigo-100 text-indigo-900',
  unclear: 'bg-slate-100 text-slate-700',
}
const intent = ref<Intent | ''>('')
watch(intent, () => (page.value = 1))

const leads = useQuery({
  queryKey: computed(() => ['admin', 'leads', page.value, q.value, intent.value]),
  queryFn: () => fetchLeads(page.value, SIZE, q.value || undefined, intent.value || undefined),
  placeholderData: keepPreviousData,
})

const exporting = ref(false)
const exportError = ref<string | null>(null)
async function exportCsv(): Promise<void> {
  exporting.value = true
  exportError.value = null
  try {
    const url = URL.createObjectURL(await downloadLeadsCsv())
    const link = document.createElement('a')
    link.href = url
    link.download = `leads-${new Date().toISOString().slice(0, 10)}.csv`
    link.click()
    URL.revokeObjectURL(url)
  } catch (e) {
    exportError.value = toProblem(e).detail
  } finally {
    exporting.value = false
  }
}

const source = (l: { utm_source: string | null; utm_campaign: string | null }) =>
  [l.utm_source, l.utm_campaign].filter(Boolean).join(' / ') || 'direct'
</script>

<template>
  <main class="mx-auto max-w-6xl space-y-4 p-6">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-2xl font-semibold">Leads</h1>
      <div class="flex flex-wrap items-center gap-3">
        <div class="w-40">
          <SelectMenu v-model="intent" :options="INTENTS" label="Intent" size="sm" />
        </div>
        <input
          v-model="search"
          type="search"
          placeholder="Name or email"
          aria-label="Search leads"
          class="rounded-md border border-slate-300 px-3 py-2 text-sm"
        />
        <BaseButton variant="secondary" :loading="exporting" @click="exportCsv"
          >Export CSV</BaseButton
        >
      </div>
    </div>
    <AlertMessage v-if="exportError">{{ exportError }}</AlertMessage>

    <AlertMessage v-if="leads.error.value">{{ toProblem(leads.error.value).detail }}</AlertMessage>
    <p v-else-if="leads.isPending.value" role="status" class="text-slate-600">Loading…</p>
    <p v-else-if="!leads.data.value?.total" class="text-slate-600" data-testid="empty">
      {{ q || intent ? 'No leads match.' : 'No leads yet.' }}
    </p>
    <template v-else-if="leads.data.value">
      <div class="overflow-x-auto">
        <table class="w-full rounded-lg bg-white text-sm shadow-sm ring-1 ring-slate-200">
          <thead class="bg-slate-50 text-left text-slate-500">
            <tr>
              <th class="px-3 py-2">Received</th>
              <th class="px-3 py-2">Name</th>
              <th class="px-3 py-2">Email</th>
              <th class="px-3 py-2">Goal</th>
              <th class="px-3 py-2">Topic</th>
              <th class="px-3 py-2">Intent</th>
              <th class="px-3 py-2">Source</th>
              <th class="px-3 py-2">Emails</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="lead in leads.data.value.items" :key="lead.id" data-testid="lead-row">
              <td class="whitespace-nowrap px-3 py-2">
                {{ new Date(lead.created_at).toLocaleDateString('en-GB') }}
              </td>
              <td class="px-3 py-2">{{ lead.name }}</td>
              <td class="px-3 py-2">{{ lead.email }}</td>
              <td class="max-w-xs truncate px-3 py-2" :title="lead.goal">{{ lead.goal }}</td>
              <td class="px-3 py-2 capitalize">{{ lead.topic ?? '–' }}</td>
              <td class="px-3 py-2">
                <span
                  v-if="lead.intent"
                  :class="['rounded-full px-2 py-0.5 capitalize', INTENT_STYLES[lead.intent]]"
                  >{{ lead.intent }}</span
                >
                <template v-else>–</template>
              </td>
              <td class="px-3 py-2">{{ source(lead) }}</td>
              <td class="px-3 py-2">
                {{ lead.unsubscribed_at ? 'unsubscribed' : `${lead.followups_sent} / 3` }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <nav class="flex items-center justify-between text-sm" aria-label="Pagination">
        <span
          >Page {{ leads.data.value.page }} of {{ Math.max(leads.data.value.pages, 1) }} ·
          {{ leads.data.value.total }} leads</span
        >
        <div class="flex gap-2">
          <BaseButton variant="secondary" :disabled="page <= 1" @click="page--"
            >Previous</BaseButton
          >
          <BaseButton variant="secondary" :disabled="page >= leads.data.value.pages" @click="page++"
            >Next</BaseButton
          >
        </div>
      </nav>
    </template>
  </main>
</template>
