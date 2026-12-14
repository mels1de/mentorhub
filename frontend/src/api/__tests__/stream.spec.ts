import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { installAuthInterceptors } from '../authInterceptor'
import { http } from '../http'
import { toProblem } from '../problem'
import { postForEvents, readEvents } from '../stream'

function bodyOf(...chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk))
      controller.close()
    },
  })
}

async function all<T>(events: AsyncGenerator<T>): Promise<T[]> {
  const result: T[] = []
  for await (const event of events) result.push(event)
  return result
}

const sse = (text: string) =>
  new Response(text, { status: 200, headers: { 'content-type': 'text/event-stream' } })
const problem = (status: number, code: string) =>
  new Response(JSON.stringify({ code, detail: 'Nope.' }), {
    status,
    headers: { 'content-type': 'application/problem+json' },
  })
const post = () => all(postForEvents('/ai/match', {}, new AbortController().signal))

describe('readEvents', () => {
  it('puts together events split between chunks and skips keep-alive comments', async () => {
    const body = bodyOf(
      'data: {"n":',
      '1}\n',
      '\n: ping\n\ndata: {"n":2}\r\n\r\nda',
      'ta: {"n":3}\n\n',
    )

    expect(await all(readEvents(body))).toEqual([{ n: 1 }, { n: 2 }, { n: 3 }])
  })

  it('keeps letters whose bytes arrive in different chunks', async () => {
    const bytes = new TextEncoder().encode('data: "їжак"\n\n')
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(bytes.slice(0, 8))
        controller.enqueue(bytes.slice(8))
        controller.close()
      },
    })

    expect(await all(readEvents(body))).toEqual(['їжак'])
  })
})

describe('postForEvents', () => {
  // Node, unlike a browser, has no page address to resolve a relative URL against.
  beforeEach(() => {
    http.defaults.baseURL = 'http://localhost/api/v1'
  })
  afterEach(() => {
    http.defaults.baseURL = '/api/v1'
    vi.unstubAllGlobals()
  })

  it('turns an error response into a problem', async () => {
    vi.stubGlobal('fetch', vi.fn<typeof fetch>().mockResolvedValue(problem(503, 'ai_disabled')))

    const error = await post().catch((e: unknown) => e)

    expect(toProblem(error)).toMatchObject({ status: 503, code: 'ai_disabled', detail: 'Nope.' })
  })

  it('refreshes an expired login and repeats the request', async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(problem(401, 'invalid_token'))
      .mockResolvedValueOnce(sse('data: "ok"\n\n'))
    vi.stubGlobal('fetch', fetchMock)
    const refresh = vi.fn<() => Promise<string | null>>().mockResolvedValue('fresh')
    const eject = installAuthInterceptors(http, {
      getToken: () => 'old',
      refresh,
      onSessionExpired: vi.fn<() => void>(),
    })

    expect(await post()).toEqual(['ok'])
    expect(refresh).toHaveBeenCalledOnce()
    eject()
  })
})
