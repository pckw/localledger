import { useMutation, useQueryClient } from '@tanstack/react-query'
import { apiPostForm, apiPostJson } from '../../api/client'
import type { Schemas } from '../../api/types'

export type FinanzblickPreview = Schemas['FinanzblickPreviewOut']
export type SourceCategory = Schemas['SourceCategoryOut']
export type CategoryMapping = Schemas['CategoryMappingIn']
export type FinanzblickResult = Schemas['FinanzblickResultOut']
export type FinanzblickCommit = Schemas['FinanzblickCommitIn']

export function usePreviewFinanzblick() {
  return useMutation({
    mutationFn: ({ file, account }: { file: File; account: string | null }) => {
      const form = new FormData()
      form.append('file', file, file.name)
      if (account !== null) {
        form.append('account', account)
      }
      return apiPostForm<FinanzblickPreview>('/api/imports/finanzblick/preview', form)
    },
  })
}

export function useCommitFinanzblick() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ previewId, body }: { previewId: string; body: FinanzblickCommit }) =>
      apiPostJson<FinanzblickResult>(
        `/api/imports/finanzblick/${encodeURIComponent(previewId)}/commit`,
        body,
      ),
    onSuccess: async () => {
      // A commit also creates categories and changes transactions.
      await queryClient.invalidateQueries()
    },
  })
}
