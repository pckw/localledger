import { useQuery } from '@tanstack/react-query'
import { apiGet } from '../../api/client'

export const accountsKey = ['accounts'] as const

export function useAccounts() {
  return useQuery({ queryKey: accountsKey, queryFn: () => apiGet('/api/accounts') })
}
