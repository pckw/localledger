import { useCallback, useState } from 'react'
import { ApiError } from '../../api/client'
import { useCategories, type Category } from '../categories/api'
import { useCreateAndApplyRule } from '../rules/api'
import {
  fetchRuleSuggestion,
  useCounterpartyGroups,
  useTransactions,
  type CounterpartyGroup,
  type Transaction,
} from './api'
import { AssignmentNotice, type Assignment } from './AssignmentNotice'
import { CounterpartyGroups } from './CounterpartyGroups'
import { FilterBar } from './FilterBar'
import type { TransactionFilter, TransactionMode } from './filter'
import { RulePanel, type RuleDraftInput } from './RulePanel'
import { TransactionTable } from './TransactionTable'

interface TransactionsPageProps {
  initialFilter?: TransactionFilter
  initialMode?: TransactionMode
  /** Set when the list was opened from the report. */
  onBackToReport?: () => void
}

function TransactionList({
  filter,
  categories,
  onCreateRule,
  onCategorized,
}: {
  filter: TransactionFilter
  categories: readonly Category[]
  onCreateRule: (transaction: Transaction) => void
  onCategorized: (previous: Transaction, categoryId: number | null) => void
}) {
  const [page, setPage] = useState(0)
  const transactions = useTransactions(filter, page)

  if (transactions.isPending) {
    return <p>Lade Umsätze …</p>
  }
  if (transactions.isError) {
    return <p role="alert">{transactions.error.message}</p>
  }
  return (
    <TransactionTable
      items={transactions.data.items}
      total={transactions.data.total}
      page={page}
      categories={categories}
      onPageChange={setPage}
      onCreateRule={onCreateRule}
      onCategorized={onCategorized}
    />
  )
}

function ruleForGroup(group: CounterpartyGroup): RuleDraftInput {
  return {
    name: group.counterparty,
    category_id: null,
    priority: 100,
    active: true,
    conditions: [{ field: 'counterparty', operator: 'equals', value: group.counterparty }],
  }
}

function GroupList({
  filter,
  categories,
  onAssigned,
  onShow,
  onCreateRule,
}: {
  filter: TransactionFilter
  categories: readonly Category[]
  onAssigned: (assignment: Assignment) => void
  onShow: (counterparty: string) => void
  onCreateRule: (group: CounterpartyGroup) => void
}) {
  const groups = useCounterpartyGroups(filter)
  const assign = useCreateAndApplyRule()
  if (groups.isPending) {
    return <p>Lade Gruppen …</p>
  }
  if (groups.isError) {
    return <p role="alert">{groups.error.message}</p>
  }
  return (
    <>
      {assign.isError && (
        <p role="alert" className="notice notice--error">
          {assign.error.message}
        </p>
      )}
      <p className="hint">
        Eine Kategorie gilt für alle Umsätze der Gegenpartei, auch für künftige: Die App legt dafür
        eine Regel an.
      </p>
      <CounterpartyGroups
        groups={groups.data}
        categories={categories}
        disabled={assign.isPending}
        onAssign={(group, categoryId) => {
          assign.mutate(
            { ...ruleForGroup(group), category_id: categoryId },
            {
              onSuccess: (applied) => {
                onAssigned({ kind: 'rule', applied })
              },
            },
          )
        }}
        onShow={onShow}
        onCreateRule={onCreateRule}
      />
    </>
  )
}

export function TransactionsPage({
  initialFilter = {},
  initialMode = 'list',
  onBackToReport,
}: TransactionsPageProps) {
  const [chosenFilter, setFilter] = useState<TransactionFilter>(initialFilter)
  // A reset also has to clear the search text being typed in the filter bar.
  const [resets, setResets] = useState(0)
  const [mode, setMode] = useState<TransactionMode>(initialMode)
  const [ruleDraft, setRuleDraft] = useState<RuleDraftInput | null>(null)
  const [assignment, setAssignment] = useState<Assignment | null>(null)
  const [ruleError, setRuleError] = useState<string | null>(null)
  const categories = useCategories()
  const changeFilter = useCallback((next: TransactionFilter) => {
    setFilter(next)
  }, [])

  async function ruleFromTransaction(transaction: Transaction) {
    setRuleError(null)
    try {
      setRuleDraft(await fetchRuleSuggestion(transaction.id))
    } catch (error) {
      setRuleError(error instanceof ApiError ? error.message : 'Vorschlag nicht möglich.')
    }
  }

  function ruleFromGroup(group: CounterpartyGroup) {
    setRuleError(null)
    setRuleDraft(ruleForGroup(group))
  }

  if (categories.isPending) {
    return <p>Lade …</p>
  }
  if (categories.isError) {
    return <p role="alert">{categories.error.message}</p>
  }

  // The filter outlives visits to other views, where its category may have been deleted.
  const filter =
    typeof chosenFilter.category === 'number' &&
    !categories.data.some((category) => category.id === chosenFilter.category)
      ? { ...chosenFilter, category: undefined }
      : chosenFilter

  // Lists restart (page 1, no selection) whenever the filter changes.
  const listKey = JSON.stringify(filter)

  return (
    <div className="page page--wide">
      {onBackToReport !== undefined && (
        <button type="button" className="link" onClick={onBackToReport}>
          ‹ Zurück zur Auswertung
        </button>
      )}
      <h1>Umsätze</h1>

      <div className="toolbar">
        <FilterBar
          key={resets}
          filter={filter}
          categories={categories.data}
          onChange={changeFilter}
          onReset={() => {
            setFilter({})
            setResets(resets + 1)
          }}
        />
        <div className="segmented" role="group" aria-label="Darstellung">
          <button
            type="button"
            aria-pressed={mode === 'list'}
            onClick={() => {
              setMode('list')
            }}
          >
            Liste
          </button>
          <button
            type="button"
            aria-pressed={mode === 'groups'}
            onClick={() => {
              setMode('groups')
            }}
          >
            Nach Gegenpartei
          </button>
        </div>
      </div>

      {filter.counterparty !== undefined && (
        <p className="chip">
          Gegenpartei: <strong>{filter.counterparty || '(ohne)'}</strong>{' '}
          <button
            type="button"
            className="link"
            aria-label="Gegenpartei-Filter entfernen"
            onClick={() => {
              setFilter({ ...filter, counterparty: undefined })
            }}
          >
            ✕
          </button>
        </p>
      )}

      {ruleError !== null && (
        <p role="alert" className="notice notice--error">
          {ruleError}
        </p>
      )}
      {ruleDraft !== null && (
        <RulePanel
          key={JSON.stringify(ruleDraft)}
          initial={ruleDraft}
          categories={categories.data}
          onClose={() => {
            setRuleDraft(null)
          }}
        />
      )}

      {mode === 'list' ? (
        <TransactionList
          key={listKey}
          filter={filter}
          categories={categories.data}
          onCreateRule={(transaction) => {
            void ruleFromTransaction(transaction)
          }}
          onCategorized={(previous, categoryId) => {
            setAssignment({ kind: 'single', previous, categoryId })
          }}
        />
      ) : (
        <GroupList
          filter={filter}
          categories={categories.data}
          onAssigned={setAssignment}
          onShow={(counterparty) => {
            setFilter({ ...filter, counterparty })
            setMode('list')
          }}
          onCreateRule={ruleFromGroup}
        />
      )}
      {assignment !== null && (
        <AssignmentNotice
          key={
            assignment.kind === 'single'
              ? `${String(assignment.previous.id)}-${String(assignment.categoryId)}`
              : `rule-${String(assignment.applied.rule.id)}`
          }
          assignment={assignment}
          categories={categories.data}
          onChange={setAssignment}
        />
      )}
    </div>
  )
}
