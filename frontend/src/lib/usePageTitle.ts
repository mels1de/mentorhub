import { watchEffect } from 'vue'

export const APP_NAME = 'MentorHub'

export function pageTitle(title: string | null | undefined): string {
  return title ? `${title} · ${APP_NAME}` : APP_NAME
}

/**
 * Names the tab after something loaded on the page, e.g. a mentor; the route's title until
 * then. Nothing to undo on leaving: the router sets the next page's title after navigation.
 */
export function usePageTitle(title: () => string | null | undefined): void {
  const routeTitle = document.title
  watchEffect(() => {
    const value = title()
    document.title = value ? pageTitle(value) : routeTitle
  })
}
