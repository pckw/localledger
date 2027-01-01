import { formatDate } from '../../components/format'
import { CategoryOptions } from '../categories/CategoryOptions'
import type { Category } from '../categories/api'
import type { CategoryChoice, Transaction } from './api'

const SOURCE_LABELS: Record<Transaction['category_source'], string> = {
  manual: 'manuell',
  rule: 'Regel',
  // Kept from a deleted rule or after removing the manual mark: automatic, no badge.
  kept: '',
  none: '',
}

const UNSET = ''
const NONE = 'none'

function currentValue(transaction: Transaction): string {
  if (transaction.category_id !== null) {
    return String(transaction.category_id)
  }
  return transaction.category_source === 'manual' ? NONE : UNSET
}

interface CategoryCellProps {
  transaction: Transaction
  categories: readonly Category[]
  disabled: boolean
  onChange: (category: CategoryChoice) => void
}

/** Inline category choice; shows where an automatic category came from. */
export function CategoryCell({ transaction, categories, disabled, onChange }: CategoryCellProps) {
  const isManual = transaction.category_source === 'manual'
  const source = SOURCE_LABELS[transaction.category_source]
  const description = transaction.counterparty || 'Umsatz'

  return (
    <div className="category-cell">
      <select
        aria-label={`Kategorie für ${description} am ${formatDate(transaction.booking_date)}`}
        value={currentValue(transaction)}
        disabled={disabled}
        onChange={(event) => {
          const value = event.target.value
          onChange(value === NONE ? null : Number(value))
        }}
      >
        {currentValue(transaction) === UNSET && (
          <option value={UNSET} disabled>
            Ohne Kategorie
          </option>
        )}
        <option value={NONE}>Keine Kategorie (manuell)</option>
        <CategoryOptions categories={categories} keepId={transaction.category_id} />
      </select>
      {isManual ? (
        <button
          type="button"
          className="badge badge--manual badge--removable"
          title="Markierung entfernen: Die Kategorie bleibt, Regeln dürfen sie wieder ändern."
          aria-label={`Markierung „manuell“ bei ${description} entfernen`}
          disabled={disabled}
          onClick={() => {
            onChange('auto')
          }}
        >
          manuell <span aria-hidden="true">×</span>
        </button>
      ) : (
        source !== '' && (
          <span className={`badge badge--${transaction.category_source}`}>{source}</span>
        )
      )}
    </div>
  )
}
