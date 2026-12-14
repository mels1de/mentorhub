import axios, { isAxiosError, type AxiosAdapter } from 'axios'

import { http } from './http'

const fetchAdapter = axios.getAdapter('fetch')

/** With `responseType: 'stream'` an error body is a stream too; everyone expects parsed JSON. */
const streamAdapter: AxiosAdapter = async (config) => {
  try {
    return await fetchAdapter(config)
  } catch (error) {
    if (isAxiosError(error) && error.response?.data instanceof ReadableStream) {
      const text = await new Response(error.response.data).text()
      try {
        error.response.data = JSON.parse(text)
      } catch {
        error.response.data = null
      }
    }
    throw error
  }
}

/** JSON payloads of a server-sent events body. */
export async function* readEvents<T>(body: ReadableStream<Uint8Array>): AsyncGenerator<T> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) return
      buffer += decoder.decode(value, { stream: true }).replaceAll('\r', '')
      // A chunk from the network may hold half an event or several.
      const blocks = buffer.split('\n\n')
      buffer = blocks.pop() ?? ''
      for (const block of blocks) {
        const data = block
          .split('\n')
          .filter((line) => line.startsWith('data:'))
          .map((line) => line.slice(5).trimStart())
          .join('\n')
        if (data) yield JSON.parse(data) as T
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined)
  }
}

/** POST through the shared client, so login refresh works, and read the answer as it arrives. */
export async function* postForEvents<T>(
  url: string,
  body: unknown,
  signal: AbortSignal,
): AsyncGenerator<T> {
  const response = await http.post<ReadableStream<Uint8Array>>(url, body, {
    adapter: streamAdapter,
    responseType: 'stream',
    headers: { Accept: 'text/event-stream' },
    timeout: 0,
    signal,
  })
  yield* readEvents<T>(response.data)
}
