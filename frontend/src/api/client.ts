import type { paths } from './generated/schema'
import { readSessionToken, TOKEN_HEADER } from './session'

/** Error with the German message the API sends in `detail`. */
export class ApiError extends Error {
  readonly status: number
  readonly problems: string[]

  constructor(status: number, message: string, problems: string[] = []) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.problems = problems
  }
}

type GetPath = {
  [P in keyof paths]: paths[P] extends { get: { responses: { 200: unknown } } } ? P : never
}[keyof paths]

type GetResponse<P extends GetPath> = paths[P] extends {
  get: { responses: { 200: { content: { 'application/json': infer R } } } }
}
  ? R
  : never

const sessionToken = readSessionToken()

/** Relative to the page, so the app also works below a path like /finanzplaner/ (ADR 0013). */
export function resolveApiPath(path: string, pageUrl: string = document.baseURI): string {
  const url = new URL(`.${path}`, pageUrl)
  return url.pathname + url.search
}

/** Sends the request with the session token; throws `ApiError` for error responses. */
async function send(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers)
  if (sessionToken !== null) {
    headers.set(TOKEN_HEADER, sessionToken)
  }
  const response = await fetch(resolveApiPath(path), { ...init, headers })
  if (!response.ok) {
    let message = `Fehler ${String(response.status)}`
    let problems: string[] = []
    try {
      const body = (await response.json()) as { detail?: unknown; problems?: unknown }
      if (typeof body.detail === 'string') {
        message = body.detail
      }
      if (Array.isArray(body.problems)) {
        problems = body.problems.filter((p): p is string => typeof p === 'string')
      }
    } catch {
      // Body is not JSON; keep the generic message.
    }
    throw new ApiError(response.status, message, problems)
  }
  return response
}

/** Low-level request; components use TanStack Query hooks built on top of this. */
export async function apiRequest(path: string, init: RequestInit = {}): Promise<unknown> {
  const response = await send(path, init)
  if (response.status === 204) {
    return undefined
  }
  return response.json()
}

/** Typed GET for paths without parameters. */
export async function apiGet<P extends GetPath>(path: P): Promise<GetResponse<P>> {
  return (await apiRequest(path)) as GetResponse<P>
}

/**
 * GET a file and hand it to the browser as a download; returns the file name.
 * A plain link would not work because it cannot send the session token.
 */
export async function apiDownload(path: string, fallbackName: string): Promise<string> {
  const response = await send(path)
  const disposition = response.headers.get('Content-Disposition') ?? ''
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? fallbackName
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = name
  document.body.append(link)
  link.click()
  link.remove()
  // Some browsers read the file only after the click has been handled.
  setTimeout(() => {
    URL.revokeObjectURL(url)
  }, 60_000)
  return name
}

/** POST with a JSON body; the caller names the response type from `Schemas`. */
export async function apiPostJson<T>(path: string, body: unknown): Promise<T> {
  return (await apiRequest(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })) as T
}

/** POST multipart form data (file uploads). */
export async function apiPostForm<T>(path: string, form: FormData): Promise<T> {
  return (await apiRequest(path, { method: 'POST', body: form })) as T
}

export async function apiDelete(path: string): Promise<void> {
  await apiRequest(path, { method: 'DELETE' })
}

type QueryValue = string | number | boolean | readonly (string | number)[] | null | undefined

/** Query string from a plain object; `null`/`undefined` are left out, arrays repeat the key. */
export function toQueryString(query: Record<string, QueryValue>): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value === null || value === undefined) {
      continue
    }
    const values: readonly (string | number | boolean)[] = Array.isArray(value)
      ? (value as readonly (string | number)[])
      : [value as string | number | boolean]
    for (const item of values) {
      params.append(key, String(item))
    }
  }
  const text = params.toString()
  return text === '' ? '' : `?${text}`
}

/** Typed GET with query parameters. */
export async function apiGetQuery<P extends GetPath>(
  path: P,
  query: Record<string, QueryValue>,
): Promise<GetResponse<P>> {
  return (await apiRequest(`${path}${toQueryString(query)}`)) as GetResponse<P>
}

export async function apiPatchJson<T>(path: string, body: unknown): Promise<T> {
  return (await apiRequest(path, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })) as T
}

export async function apiPutJson<T>(path: string, body: unknown): Promise<T> {
  return (await apiRequest(path, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })) as T
}
