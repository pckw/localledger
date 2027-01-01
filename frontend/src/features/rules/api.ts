import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiDelete, apiGet, apiPatchJson, apiPostJson } from '../../api/client'
import type { Schemas } from '../../api/types'

export type Rule = Schemas['RuleOut']
export type RuleDraft = Schemas['RuleIn']
export type RuleTestResult = Schemas['RuleTestOut']

export const rulesKey = ['rules'] as const

export function useRules() {
  return useQuery({ queryKey: rulesKey, queryFn: () => apiGet('/api/rules') })
}

/** Rule changes can change categories everywhere; refresh all server state. */
function useInvalidateAll() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries()
}

export function useTestRule() {
  return useMutation({
    mutationFn: ({ draft, ruleId }: { draft: RuleDraft; ruleId: number | null }) =>
      apiPostJson<RuleTestResult>('/api/rules/test', { ...draft, rule_id: ruleId }),
  })
}

/** Run all rules again (manual categories stay untouched). */
export async function applyRules(): Promise<number> {
  const result = await apiPostJson<Schemas['CountResponse']>('/api/rules/apply', {})
  return result.count
}

export function useApplyRules() {
  const invalidate = useInvalidateAll()
  return useMutation({ mutationFn: applyRules, onSuccess: invalidate })
}

/** Create or update a rule and apply all rules, so the change takes effect right away. */
export function useSaveRule() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: async ({ draft, ruleId }: { draft: RuleDraft; ruleId: number | null }) => {
      const rule =
        ruleId === null
          ? await apiPostJson<Rule>('/api/rules', draft)
          : await apiPatchJson<Rule>(`/api/rules/${String(ruleId)}`, draft)
      return { rule, changed: await applyRules() }
    },
    onSuccess: invalidate,
  })
}

export type AppliedRule = Schemas['AppliedRuleOut']

/** Create a rule in one step; the result can be passed to `useRevertRule`. */
export function useCreateAndApplyRule() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (draft: RuleDraft) =>
      apiPostJson<AppliedRule>('/api/rules/create-and-apply', draft),
    onSuccess: invalidate,
  })
}

/** Delete a just created rule and give its transactions their former categories back. */
export function useRevertRule() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: ({ rule, previous }: AppliedRule) =>
      apiPostJson<Schemas['CountResponse']>(`/api/rules/${String(rule.id)}/revert`, { previous }),
    onSuccess: invalidate,
  })
}

export function useSetRuleActive() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: async ({ ruleId, active }: { ruleId: number; active: boolean }) => {
      await apiPatchJson<Rule>(`/api/rules/${String(ruleId)}`, { active })
      return applyRules()
    },
    onSuccess: invalidate,
  })
}

export function useDeleteRule() {
  const invalidate = useInvalidateAll()
  return useMutation({
    // Transactions of the deleted rule become uncategorized until rules are applied again.
    mutationFn: (ruleId: number) => apiDelete(`/api/rules/${String(ruleId)}`),
    onSuccess: invalidate,
  })
}

export function useReorderRules() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (ruleIds: readonly number[]) => {
      const rules = await apiPostJson<Rule[]>('/api/rules/reorder', { rule_ids: ruleIds })
      await applyRules()
      return rules
    },
    onMutate: (ruleIds) => {
      // Show the new order immediately.
      queryClient.setQueryData<Rule[]>(rulesKey, (rules) =>
        rules === undefined
          ? rules
          : ruleIds
              .map((id) => rules.find((rule) => rule.id === id))
              .filter((rule): rule is Rule => rule !== undefined),
      )
    },
    onSettled: () => queryClient.invalidateQueries(),
  })
}
