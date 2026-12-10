import { defineAsyncComponent, type Component } from 'vue'

// import.meta.env.DEV is replaced by `false` at build time, so a production bundle doesn't
// even contain these components or the local URLs in them.
export const DevMailboxHint: Component | null = import.meta.env.DEV
  ? defineAsyncComponent(() => import('./DevMailboxHint.vue'))
  : null

export const DevToolsList: Component | null = import.meta.env.DEV
  ? defineAsyncComponent(() => import('./DevToolsList.vue'))
  : null

export const DevHeaderLinks: Component | null = import.meta.env.DEV
  ? defineAsyncComponent(() => import('./DevHeaderLinks.vue'))
  : null
