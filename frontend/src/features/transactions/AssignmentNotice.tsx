import type { ReactNode } from 'react'
import { plural } from '../../components/format'
import { categoryLabel, type Category } from '../categories/api'
import { useCreateAndApplyRule, useRevertRule, type AppliedRule } from '../rules/api'
import { useRestoreCategory, type Transaction } from './api'

/** What the user just assigned: one transaction by hand or a counterparty by a new rule. */
export type Assignment =
  | { kind: 'single'; previous: Transaction; categoryId: number | null }
  | { kind: 'rule'; applied: AppliedRule }

interface NoticeProps<A> {
  assignment: A
  categories: readonly Category[]
  onChange: (next: Assignment | null) => void
}

function Notice({
  text,
  error,
  children,
  onClose,
}: {
  text: string
  error: Error | null
  children: ReactNode
  onClose: () => void
}) {
  return (
    <div className="toast">
      <span role="status">{text}</span>
      {children}
      <button type="button" className="toast__close" aria-label="Meldung schließen" onClick={onClose}>
        ✕
      </button>
      {error !== null && <span role="alert">{error.message}</span>}
    </div>
  )
}

function SingleNotice({
  assignment: { previous, categoryId },
  categories,
  onChange,
}: NoticeProps<Extract<Assignment, { kind: 'single' }>>) {
  const restore = useRestoreCategory()
  const createRule = useCreateAndApplyRule()
  const busy = restore.isPending || createRule.isPending
  const { counterparty } = previous
  const name = counterparty || 'Umsatz'
  // If a rule already matches this counterparty, a second one would have no effect.
  const canCreateRule =
    categoryId !== null && counterparty !== '' && previous.category_source !== 'rule'

  return (
    <Notice
      text={
        categoryId === null
          ? `${name}: keine Kategorie`
          : `${name}: ${categoryLabel(categories, categoryId)} zugeordnet`
      }
      error={restore.error ?? createRule.error}
      onClose={() => {
        onChange(null)
      }}
    >
      <button
        type="button"
        disabled={busy}
        onClick={() => {
          restore.mutate(previous, {
            onSuccess: () => {
              onChange(null)
            },
          })
        }}
      >
        Rückgängig
      </button>
      {canCreateRule && (
        <button
          type="button"
          disabled={busy}
          onClick={() => {
            createRule.mutate(
              {
                name: counterparty,
                category_id: categoryId,
                priority: 100,
                active: true,
                created_from_transaction_id: previous.id,
                conditions: [
                  { field: 'counterparty', operator: 'equals', value: counterparty },
                  {
                    field: 'direction',
                    operator: 'is',
                    value: previous.amount_cents < 0 ? 'expense' : 'income',
                  },
                ],
              },
              {
                onSuccess: (applied) => {
                  onChange({ kind: 'rule', applied })
                },
              },
            )
          }}
        >
          Für alle von {counterparty} übernehmen
        </button>
      )}
    </Notice>
  )
}

function RuleNotice({
  assignment: { applied },
  categories,
  onChange,
}: NoticeProps<Extract<Assignment, { kind: 'rule' }>>) {
  const revert = useRevertRule()
  const { rule, previous } = applied

  return (
    <Notice
      text={`Regel „${rule.name}“ angelegt: ${plural(previous.length, 'Umsatz', 'Umsätze')} unter ${categoryLabel(categories, rule.category_id)} eingeordnet`}
      error={revert.error}
      onClose={() => {
        onChange(null)
      }}
    >
      <button
        type="button"
        disabled={revert.isPending}
        onClick={() => {
          revert.mutate(applied, {
            onSuccess: () => {
              onChange(null)
            },
          })
        }}
      >
        Rückgängig
      </button>
    </Notice>
  )
}

/** Confirms an assignment and offers to undo it or to extend it to the counterparty. */
export function AssignmentNotice({ assignment, ...props }: NoticeProps<Assignment>) {
  return assignment.kind === 'single' ? (
    <SingleNotice assignment={assignment} {...props} />
  ) : (
    <RuleNotice assignment={assignment} {...props} />
  )
}
