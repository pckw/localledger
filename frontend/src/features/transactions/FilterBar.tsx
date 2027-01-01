import { useEffect, useState } from 'react'
import { CategoryOptions } from '../categories/CategoryOptions'
import type { Category } from '../categories/api'
import type { Direction, TransactionFilter } from './filter'

interface FilterBarProps {
  filter: TransactionFilter
  categories: readonly Category[]
  onChange: (filter: TransactionFilter) => void
  onReset: () => void
}

const SEARCH_DELAY_MS = 300

export function FilterBar({ filter, categories, onChange, onReset }: FilterBarProps) {
  const [text, setText] = useState(filter.q ?? '')

  // Search while typing, but not on every key stroke.
  useEffect(() => {
    if (text === (filter.q ?? '')) {
      return
    }
    const timer = setTimeout(() => {
      onChange({ ...filter, q: text })
    }, SEARCH_DELAY_MS)
    return () => {
      clearTimeout(timer)
    }
  }, [text, filter, onChange])

  const active = text !== '' || Object.values(filter).some((v) => v !== undefined && v !== '')
  const category = filter.category === undefined ? '' : String(filter.category)

  return (
    <div className="filter-bar" role="search">
      <label>
        Suche
        <input
          type="search"
          value={text}
          placeholder="Gegenpartei, Zweck, Notiz …"
          onChange={(event) => {
            setText(event.target.value)
          }}
        />
      </label>
      <label>
        Von
        <input
          type="date"
          value={filter.from ?? ''}
          onChange={(event) => {
            onChange({ ...filter, from: event.target.value || undefined })
          }}
        />
      </label>
      <label>
        Bis
        <input
          type="date"
          value={filter.to ?? ''}
          onChange={(event) => {
            onChange({ ...filter, to: event.target.value || undefined })
          }}
        />
      </label>
      <label>
        Kategorie
        <select
          value={category}
          onChange={(event) => {
            const value = event.target.value
            onChange({
              ...filter,
              category: value === '' ? undefined : value === 'none' ? 'none' : Number(value),
            })
          }}
        >
          <option value="">Alle</option>
          <option value="none">Ohne Kategorie</option>
          <CategoryOptions
            categories={categories}
            keepId={typeof filter.category === 'number' ? filter.category : null}
          />
        </select>
      </label>
      <label>
        Art
        <select
          value={filter.direction ?? ''}
          onChange={(event) => {
            const value = event.target.value
            onChange({ ...filter, direction: value === '' ? undefined : (value as Direction) })
          }}
        >
          <option value="">Einnahmen und Ausgaben</option>
          <option value="expense">Nur Ausgaben</option>
          <option value="income">Nur Einnahmen</option>
        </select>
      </label>
      <button type="button" disabled={!active} onClick={onReset}>
        Filter zurücksetzen
      </button>
    </div>
  )
}
