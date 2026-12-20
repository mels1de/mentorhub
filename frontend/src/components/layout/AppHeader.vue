<script setup lang="ts">
import { useQueryClient } from '@tanstack/vue-query'
import {
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuPortal,
  DropdownMenuRoot,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from 'reka-ui'
import { computed, nextTick, useTemplateRef, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { DevHeaderLinks } from '@/components/dev'
import { useChatUnread } from '@/features/chat/useChats'
import NotificationBell from '@/features/notifications/NotificationBell.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const queryClient = useQueryClient()
const chatUnread = useChatUnread()

async function logout(): Promise<void> {
  await auth.logout()
  // Cached responses belong to the previous user.
  queryClient.clear()
  await router.replace({ name: 'login' })
}

const main = computed(() => [
  { name: 'catalog', label: 'Find a mentor' },
  ...(auth.isAuthenticated
    ? [
        { name: 'ai-match', label: 'AI match' },
        { name: 'plans', label: 'Learning plan' },
        { name: 'assistant', label: 'Assistant' },
      ]
    : [{ name: 'get-matched', label: 'Get matched' }]),
  ...(auth.hasRole('mentee', 'mentor')
    ? [
        { name: 'bookings', label: 'My bookings' },
        { name: 'chats', label: 'Messages', badge: chatUnread.data.value ?? 0 },
      ]
    : []),
])
const personal = computed(() => [
  { name: 'account', label: 'Account' },
  ...(auth.hasRole('mentor') ? [{ name: 'mentor-profile', label: 'Mentor profile' }] : []),
  ...(auth.hasRole('admin')
    ? [
        { name: 'admin-users', label: 'Users' },
        { name: 'admin-skills', label: 'Skills' },
        { name: 'admin-leads', label: 'Leads' },
        { name: 'admin-reviews', label: 'Review comments' },
      ]
    : []),
])
// On phones the links scroll sideways: keep the current page's link in view.
const strip = useTemplateRef<HTMLElement>('strip')
watch(
  // The list grows once the session is restored, after the first render.
  [() => route.name, () => main.value.length],
  async () => {
    await nextTick()
    strip.value
      ?.querySelector('[aria-current="page"]')
      ?.scrollIntoView?.({ block: 'nearest', inline: 'center' })
  },
  { immediate: true },
)

const menuItem =
  'block w-full cursor-pointer rounded-lg px-3 py-2 text-left text-sm outline-none data-[highlighted]:bg-indigo-50 data-[highlighted]:text-indigo-900'
</script>

<template>
  <header class="sticky top-0 z-40 border-b border-slate-200 bg-white/85 backdrop-blur">
    <nav
      class="mx-auto flex max-w-6xl items-center gap-x-1 gap-y-2 px-6 py-3 text-sm max-md:flex-wrap"
      aria-label="Main"
    >
      <RouterLink
        :to="{ name: 'home' }"
        class="mr-4 flex items-center gap-2 text-base font-bold tracking-tight"
      >
        <span
          class="flex size-8 items-center justify-center rounded-lg bg-linear-to-br from-indigo-600 to-violet-600 text-white"
          aria-hidden="true"
          >M</span
        >
        MentorHub
      </RouterLink>
      <!-- The fade at the right edge shows that more links are a swipe away. -->
      <div
        ref="strip"
        class="flex items-center gap-1 max-md:order-last max-md:w-full max-md:overflow-x-auto max-md:pr-10 max-md:[scrollbar-width:none] max-md:mask-r-from-85%"
      >
        <RouterLink
          v-for="link in main"
          :key="link.name"
          :to="{ name: link.name }"
          class="whitespace-nowrap rounded-lg px-3 py-2 text-slate-700 transition hover:bg-slate-100"
          active-class="bg-indigo-50 font-medium text-indigo-800"
          >{{ link.label
          }}<span
            v-if="'badge' in link && link.badge"
            class="ml-1.5 inline-block min-w-5 animate-pop-in rounded-full bg-indigo-600 px-1.5 text-center text-xs leading-5 font-semibold text-white"
            :aria-label="`${link.badge} unread`"
            data-testid="chat-badge"
            >{{ link.badge > 99 ? '99+' : link.badge }}</span
          ></RouterLink
        >
      </div>

      <div class="ml-auto flex items-center gap-4 whitespace-nowrap">
        <component :is="DevHeaderLinks" v-if="DevHeaderLinks" />
        <template v-if="auth.user">
          <NotificationBell />
          <DropdownMenuRoot :modal="false">
            <DropdownMenuTrigger
              class="flex size-9 items-center justify-center rounded-full bg-indigo-100 font-semibold text-indigo-800 uppercase transition hover:bg-indigo-200"
              aria-label="Your menu"
              data-testid="user-menu"
            >
              {{ auth.user.email[0] }}
            </DropdownMenuTrigger>
            <DropdownMenuPortal>
              <DropdownMenuContent
                align="end"
                :side-offset="8"
                class="z-50 w-60 rounded-xl bg-white p-1 shadow-xl ring-1 ring-slate-200 data-[state=closed]:animate-pop-out data-[state=open]:animate-pop-in"
              >
                <DropdownMenuLabel class="px-3 py-2 text-sm">
                  <span class="block truncate font-medium">{{ auth.user.email }}</span>
                  <span class="text-slate-500 capitalize">{{ auth.user.role }}</span>
                </DropdownMenuLabel>
                <DropdownMenuSeparator class="my-1 h-px bg-slate-100" />
                <DropdownMenuItem v-for="link in personal" :key="link.name" as-child>
                  <RouterLink :to="{ name: link.name }" :class="menuItem">{{
                    link.label
                  }}</RouterLink>
                </DropdownMenuItem>
                <DropdownMenuSeparator class="my-1 h-px bg-slate-100" />
                <DropdownMenuItem :class="menuItem" data-testid="logout" @select="logout">
                  Log out
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenuPortal>
          </DropdownMenuRoot>
        </template>
        <template v-else>
          <RouterLink :to="{ name: 'login' }" class="hover:underline">Log in</RouterLink>
          <RouterLink
            :to="{ name: 'register' }"
            class="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white transition hover:bg-indigo-700"
            >Sign up</RouterLink
          >
        </template>
      </div>
    </nav>
  </header>
</template>
