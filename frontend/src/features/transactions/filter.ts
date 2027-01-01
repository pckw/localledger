import type { Schemas } from '../../api/types'

export type Direction = Schemas['Direction']
export type TransactionMode = 'list' | 'groups'

/** Filter state of the transaction view (all optional, combined with AND). */
export interface TransactionFilter {
  from?: string
  to?: string
  /** A category (incl. subcategories) or `'none'` for uncategorized transactions. */
  category?: number | 'none'
  direction?: Direction
  q?: string
  counterparty?: string
}

/** Query parameters of `/api/transactions` and `/api/transactions/by-counterparty`. */
export function filterQuery(filter: TransactionFilter) {
  const q = filter.q?.trim()
  return {
    from: filter.from || null,
    to: filter.to || null,
    category_id: typeof filter.category === 'number' ? [filter.category] : null,
    uncategorized: filter.category === 'none' ? true : null,
    direction: filter.direction ?? null,
    q: q === undefined || q === '' ? null : q,
    counterparty: filter.counterparty ?? null,
  }
}
