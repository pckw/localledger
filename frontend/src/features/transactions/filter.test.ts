import { describe, expect, it } from 'vitest'
import { toQueryString } from '../../api/client'
import { filterQuery } from './filter'

describe('filterQuery', () => {
  it('übersetzt den Filter in Query-Parameter', () => {
    expect(
      toQueryString(
        filterQuery({ from: '2026-01-01', category: 4, direction: 'expense', q: '  rewe ' }),
      ),
    ).toBe('?from=2026-01-01&category_id=4&direction=expense&q=rewe')
    expect(toQueryString(filterQuery({ category: 'none', counterparty: 'REWE' }))).toBe(
      '?uncategorized=true&counterparty=REWE',
    )
    expect(toQueryString(filterQuery({ q: '   ' }))).toBe('')
  })
})
