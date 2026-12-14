import type { components } from './schema'
import { postForEvents } from './stream'

export type MatchRequest = components['schemas']['MatchRequest']
export type MatchEvent =
  components['schemas']['MatchesFound'] | components['schemas']['MatchExplained']

export function streamMatches(
  request: MatchRequest,
  signal: AbortSignal,
): AsyncGenerator<MatchEvent> {
  return postForEvents<MatchEvent>('/ai/match', request, signal)
}
