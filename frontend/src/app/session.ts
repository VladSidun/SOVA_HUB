
import { QueryClient } from '@tanstack/react-query'
import { ApiError, api, type Account } from '../api/client'

export const accountKey = ['account']
export const workspaceKey = ['workspaces']
export const directoryKey = ['directory']

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: (count, error) => count < 1 && (!(error instanceof ApiError) || error.status >= 500 || !error.status),
    },
  },
})

export async function getAccount(signal: AbortSignal): Promise<Account | null> {
  try {
    return await api<Account>('/me', { signal })
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    throw error
  }
}

export function setAccount(account: Account | null) {
  void queryClient.cancelQueries()
  queryClient.removeQueries({ predicate: query => query.queryKey[0] !== 'account' })
  queryClient.setQueryData(accountKey, account)
}

export async function refreshDirectory() {
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: directoryKey }),
    queryClient.invalidateQueries({ queryKey: workspaceKey }),
  ])
}
