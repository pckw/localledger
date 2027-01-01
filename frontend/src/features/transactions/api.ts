import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  apiDelete,
  apiGetQuery,
  apiPatchJson,
  apiPostJson,
  apiPutJson,
  apiRequest,
} from '../../api/client'
import type { Schemas } from '../../api/types'
import { filterQuery, type TransactionFilter } from './filter'
import type { Split, SplitPart } from './split'

export type Transaction = Schemas['TransactionOut']
export type CounterpartyGroup = Schemas['CounterpartyGroupOut']
export type RuleDraft = Schemas['RuleIn']

export const PAGE_SIZE = 100
const SPLIT_KEY = 'transaction-split'

export function useTransactions(filter: TransactionFilter, page: number) {
  return useQuery({
    queryKey: ['transactions', filter, page],
    queryFn: () =>
      apiGetQuery('/api/transactions', {
        ...filterQuery(filter),
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
    placeholderData: keepPreviousData,
  })
}

export function useCounterpartyGroups(filter: TransactionFilter) {
  return useQuery({
    queryKey: ['transactions', 'by-counterparty', filter],
    queryFn: () => apiGetQuery('/api/transactions/by-counterparty', filterQuery(filter)),
    placeholderData: keepPreviousData,
  })
}

/** Everything a category change touches: lists, groups, counts and reports. */
function useInvalidateAfterCategorization() {
  const queryClient = useQueryClient()
  // An open split editor keeps its state; it loads the current one when opened again.
  return () =>
    queryClient.invalidateQueries({ predicate: ({ queryKey }) => queryKey[0] !== SPLIT_KEY })
}

/** `category`: a category id, `null` for "explicitly none", or `'auto'` to reset. */
export type CategoryChoice = number | null | 'auto'

export function useSetCategory() {
  const invalidate = useInvalidateAfterCategorization()
  return useMutation({
    mutationFn: ({ id, category }: { id: number; category: CategoryChoice }) =>
      apiPatchJson<Transaction>(
        `/api/transactions/${String(id)}`,
        category === 'auto' ? { reset_category: true } : { category_id: category },
      ),
    onSuccess: invalidate,
  })
}

export function useBulkCategorize() {
  const invalidate = useInvalidateAfterCategorization()
  return useMutation({
    mutationFn: ({ ids, categoryId }: { ids: readonly number[]; categoryId: number | null }) =>
      apiPostJson<Schemas['CountResponse']>('/api/transactions/bulk-categorize', {
        transaction_ids: ids,
        category_id: categoryId,
      }),
    onSuccess: invalidate,
  })
}

export function useDeleteTransactions() {
  const invalidate = useInvalidateAfterCategorization()
  return useMutation({
    mutationFn: (ids: readonly number[]) =>
      apiPostJson<Schemas['CountResponse']>('/api/transactions/delete', {
        transaction_ids: ids,
      }),
    onSuccess: invalidate,
  })
}

function splitPath(id: number): string {
  return `/api/transactions/${String(id)}/split`
}

/** The original transaction and its parts (none if not split); `id` may be a part. */
export function useSplit(id: number) {
  return useQuery({
    queryKey: [SPLIT_KEY, id],
    queryFn: async () => (await apiRequest(splitPath(id))) as Split,
    // Always start editing from the current state.
    gcTime: 0,
  })
}

export function useSaveSplit() {
  const invalidate = useInvalidateAfterCategorization()
  return useMutation({
    mutationFn: ({ id, parts }: { id: number; parts: readonly SplitPart[] }) =>
      apiPutJson<Split>(splitPath(id), { parts }),
    onSuccess: invalidate,
  })
}

export function useRemoveSplit() {
  const invalidate = useInvalidateAfterCategorization()
  return useMutation({
    mutationFn: (id: number) => apiDelete(splitPath(id)),
    onSuccess: invalidate,
  })
}

export async function fetchRuleSuggestion(transactionId: number): Promise<RuleDraft> {
  return apiGetQuery('/api/rules/suggest', { transaction_id: transactionId })
}
