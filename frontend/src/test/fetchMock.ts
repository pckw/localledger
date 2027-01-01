import { vi } from 'vitest'

type Handler = (init: RequestInit | undefined) => unknown

/** Routes fetch calls by `METHOD /path` to handlers (JSON or a `Response`) and records them. */
export function mockApi(routes: Record<string, Handler>) {
  const calls: { key: string; init: RequestInit | undefined }[] = []
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    const key = `${init?.method ?? 'GET'} ${url}`
    calls.push({ key, init })
    const handler: Handler | undefined = Object.hasOwn(routes, key) ? routes[key] : undefined
    if (handler === undefined) {
      return Promise.resolve(
        new Response(JSON.stringify({ detail: `Unerwartet: ${key}` }), { status: 404 }),
      )
    }
    const body = handler(init)
    if (body === undefined) {
      return Promise.resolve(new Response(null, { status: 204 }))
    }
    if (body instanceof Response) {
      return Promise.resolve(body)
    }
    return Promise.resolve(
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
  })
  vi.stubGlobal('fetch', fetchMock)
  return { calls }
}
