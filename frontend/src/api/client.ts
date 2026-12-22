
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly fields: Record<string, string> = {},
    readonly details?: unknown,
  ) {
    super(code)
  }
}

export async function api<T>(
  path: string,
  options: { method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'; body?: unknown; signal?: AbortSignal } = {},
): Promise<T> {
  const { method = 'GET', body, signal } = options
  let response: Response
  try {
    response = await fetch('/api/v1' + path, {
      method,
      credentials: 'same-origin',
      signal,
      headers: {
        ...(method !== 'GET' && { 'X-Sova-Request': '1' }),
        ...(body !== undefined && { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ApiError(0, 'network_error')
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    if (response.status === 401 && path !== '/me' && path !== '/auth/login') {
      window.dispatchEvent(new Event('sova-session-ended'))
    }
    throw new ApiError(response.status, payload?.error?.code ?? 'server_error', payload?.error?.fields, payload?.error?.details)
  }
  if (response.status === 204) return undefined as T
  return response.json()
}

export type Locale = 'uk' | 'en'
export type Role = 'ADMIN' | 'TEACHER'

export interface Account {
  id: string
  first_name: string
  last_name: string
  email: string
  role: Role
  locale: Locale
}

export interface Entry {
  id: string
  name: string
  active: boolean
}

export interface Workspace extends Entry {
  kind: 'PERSONAL' | 'SCHOOL'
  timezone: string
  opens_at: string
  closes_at: string
}

export interface WorkspaceOption extends Workspace {
  role: Role
}

export interface Room extends Entry {
  branch_id: string | null
}

export interface Teacher {
  id: string
  first_name: string
  last_name: string
  email: string
  branch_ids: string[]
  job_title: string
  notes: string
  active: boolean
}

export type Summary = Partial<Record<'schools' | 'rooms' | 'branches' | 'teachers', number | null>>

export interface Page<T> {
  items: T[]
  has_more: boolean
}

export const pageSize = 15

export function getPage<T>(path: string, offset: number, limit: number, signal?: AbortSignal) {
  const params = new URLSearchParams({ offset: String(offset), limit: String(limit) })
  return api<Page<T>>(path + (path.includes('?') ? '&' : '?') + params, { signal })
}

export async function getChoices<T>(path: string, signal: AbortSignal) {
  const choices: T[] = []
  let more = true
  while (more) {
    const page = await getPage<T>(path, choices.length, 100, signal)
    choices.push(...page.items)
    more = page.has_more
  }
  return choices
}
