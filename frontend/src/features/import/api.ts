import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiDelete, apiGet, apiPostForm, apiPostJson } from '../../api/client'
import type { Schemas } from '../../api/types'

export type ImportPreview = Schemas['ImportPreviewOut']
export type FilePreview = Schemas['FilePreviewOut']
export type ImportResult = Schemas['ImportResultOut']
export type ImportBatch = Schemas['ImportBatchOut']

export const importHistoryKey = ['imports'] as const

export function useImportHistory() {
  return useQuery({ queryKey: importHistoryKey, queryFn: () => apiGet('/api/imports') })
}

export function usePreviewImport() {
  return useMutation({
    mutationFn: (files: readonly File[]) => {
      const form = new FormData()
      for (const file of files) {
        form.append('files', file, file.name)
      }
      return apiPostForm<ImportPreview>('/api/imports/preview', form)
    },
  })
}

export function useCommitImport() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ previewId, accountName }: { previewId: string; accountName: string | null }) =>
      apiPostJson<ImportResult>(`/api/imports/${encodeURIComponent(previewId)}/commit`, {
        account_name: accountName,
      }),
    onSuccess: async () => {
      // A commit changes accounts, transactions, reports and the history.
      await queryClient.invalidateQueries()
    },
  })
}

export function useDiscardPreview() {
  return useMutation({
    mutationFn: (previewId: string) =>
      apiDelete(`/api/imports/${encodeURIComponent(previewId)}`),
  })
}
