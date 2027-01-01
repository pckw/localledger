import { Fragment, useState } from 'react'
import { formatCents, formatCount, formatDate, plural } from '../../components/format'
import { CategoryOptions } from '../categories/CategoryOptions'
import type { Category } from '../categories/api'
import { CategoryCell } from './CategoryCell'
import { SplitEditor } from './SplitEditor'
import {
  PAGE_SIZE,
  useBulkCategorize,
  useDeleteTransactions,
  useSetCategory,
  type Transaction,
} from './api'

interface TransactionTableProps {
  items: readonly Transaction[]
  total: number
  page: number
  categories: readonly Category[]
  onPageChange: (page: number) => void
  onCreateRule: (transaction: Transaction) => void
  /** Called with the transaction as it was before its category was chosen by hand. */
  onCategorized: (previous: Transaction, categoryId: number | null) => void
}

function BulkBar({
  selected,
  categories,
  onDone,
}: {
  selected: readonly number[]
  categories: readonly Category[]
  onDone: () => void
}) {
  const [choice, setChoice] = useState('')
  const bulk = useBulkCategorize()
  const remove = useDeleteTransactions()
  const error = bulk.error ?? remove.error

  return (
    <form
      className="bulk-bar"
      aria-label="Sammelzuordnung"
      onSubmit={(event) => {
        event.preventDefault()
        bulk.mutate(
          { ids: selected, categoryId: choice === 'none' ? null : Number(choice) },
          { onSuccess: onDone },
        )
      }}
    >
      <span>{plural(selected.length, 'Umsatz', 'Umsätze')} ausgewählt</span>
      <select
        aria-label="Kategorie für die Auswahl"
        value={choice}
        onChange={(event) => {
          setChoice(event.target.value)
        }}
      >
        <option value="" disabled>
          Kategorie wählen …
        </option>
        <option value="none">Keine Kategorie</option>
        <CategoryOptions categories={categories} />
      </select>
      <button type="submit" className="primary" disabled={choice === '' || bulk.isPending}>
        Zuordnen
      </button>
      <button
        type="button"
        className="danger"
        disabled={remove.isPending}
        onClick={() => {
          if (
            window.confirm(
              `${plural(selected.length, 'Umsatz', 'Umsätze')} löschen? Das lässt sich nicht rückgängig machen. Auch bei einem späteren Import ${selected.length === 1 ? 'wird er' : 'werden sie'} nicht wieder angelegt.`,
            )
          ) {
            remove.mutate(selected, { onSuccess: onDone })
          }
        }}
      >
        Löschen
      </button>
      {error !== null && <span role="alert">{error.message}</span>}
    </form>
  )
}

/** Paged transaction list with inline and bulk categorization. */
export function TransactionTable({
  items,
  total,
  page,
  categories,
  onPageChange,
  onCreateRule,
  onCategorized,
}: TransactionTableProps) {
  const [selected, setSelected] = useState<ReadonlySet<number>>(new Set())
  const [splitId, setSplitId] = useState<number | null>(null)
  const setCategory = useSetCategory()
  const pageIds = items.map((t) => t.id)
  const selectedOnPage = pageIds.filter((id) => selected.has(id))
  const allSelected = pageIds.length > 0 && selectedOnPage.length === pageIds.length
  const first = page * PAGE_SIZE + 1
  const last = page * PAGE_SIZE + items.length

  function toggle(id: number) {
    const next = new Set(selected)
    if (next.has(id)) {
      next.delete(id)
    } else {
      next.add(id)
    }
    setSelected(next)
  }

  if (items.length === 0) {
    return <p>Keine Umsätze für diesen Filter.</p>
  }

  return (
    <>
      {selectedOnPage.length > 0 && (
        <BulkBar
          selected={selectedOnPage}
          categories={categories}
          onDone={() => {
            setSelected(new Set())
          }}
        />
      )}
      {setCategory.isError && (
        <p role="alert" className="notice notice--error">
          {setCategory.error.message}
        </p>
      )}
      <table className="transactions">
        <thead>
          <tr>
            <th scope="col">
              <input
                type="checkbox"
                aria-label="Alle Umsätze dieser Seite auswählen"
                checked={allSelected}
                onChange={() => {
                  setSelected(allSelected ? new Set() : new Set(pageIds))
                }}
              />
            </th>
            <th scope="col">Datum</th>
            <th scope="col">Gegenpartei</th>
            <th scope="col">Verwendungszweck</th>
            <th scope="col" className="number">
              Betrag
            </th>
            <th scope="col">Kategorie</th>
            <th scope="col">
              <span className="visually-hidden">Aktionen</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((transaction) => (
            <Fragment key={transaction.id}>
              <tr>
                <td>
                  <input
                    type="checkbox"
                    aria-label={`${transaction.counterparty || 'Umsatz'} am ${formatDate(transaction.booking_date)} auswählen`}
                    checked={selected.has(transaction.id)}
                    onChange={() => {
                      toggle(transaction.id)
                    }}
                  />
                </td>
                <td>{formatDate(transaction.booking_date)}</td>
                <td>
                  {transaction.counterparty || '–'}
                  <div className="note">{transaction.booking_text}</div>
                </td>
                <td className="purpose">
                  {transaction.purpose}
                  {transaction.note !== null && <div className="note">Notiz: {transaction.note}</div>}
                </td>
                <td className={`number ${transaction.amount_cents < 0 ? 'expense' : 'income'}`}>
                  {formatCents(transaction.amount_cents)}
                  {transaction.split_total_cents !== null && (
                    <div className="note">Teil von {formatCents(transaction.split_total_cents)}</div>
                  )}
                </td>
                <td>
                  <CategoryCell
                    transaction={transaction}
                    categories={categories}
                    disabled={setCategory.isPending}
                    onChange={(category) => {
                      setCategory.mutate(
                        { id: transaction.id, category },
                        {
                          onSuccess: () => {
                            if (category !== 'auto') {
                              onCategorized(transaction, category)
                            }
                          },
                        },
                      )
                    }}
                  />
                </td>
                <td>
                  <div className="row-actions">
                    {transaction.category_id !== null && (
                      <button
                        type="button"
                        className="link"
                        onClick={() => {
                          onCreateRule(transaction)
                        }}
                      >
                        Regel …
                      </button>
                    )}
                    <button
                      type="button"
                      className="link"
                      aria-expanded={splitId === transaction.id}
                      onClick={() => {
                        setSplitId(splitId === transaction.id ? null : transaction.id)
                      }}
                    >
                      {transaction.split_parent_id === null ? 'Aufteilen …' : 'Aufteilung …'}
                    </button>
                  </div>
                </td>
              </tr>
              {splitId === transaction.id && (
                <tr>
                  <td colSpan={7}>
                    <SplitEditor
                      transactionId={transaction.id}
                      categories={categories}
                      onClose={() => {
                        setSplitId(null)
                      }}
                    />
                  </td>
                </tr>
              )}
            </Fragment>
          ))}
        </tbody>
      </table>
      <div className="pager">
        <span>
          {formatCount(first)}–{formatCount(last)} von {formatCount(total)}
        </span>
        <button
          type="button"
          disabled={page === 0}
          onClick={() => {
            onPageChange(page - 1)
          }}
        >
          Zurück
        </button>
        <button
          type="button"
          disabled={last >= total}
          onClick={() => {
            onPageChange(page + 1)
          }}
        >
          Weiter
        </button>
      </div>
    </>
  )
}
