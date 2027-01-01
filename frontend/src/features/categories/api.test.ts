import { describe, expect, it } from 'vitest'
import { categoryLabel, categoryTree, type Category } from './api'

function category(overrides: Partial<Category> & Pick<Category, 'id' | 'name'>): Category {
  return {
    parent_id: null,
    kind: 'expense',
    color: null,
    sort_order: 0,
    archived: false,
    running_cost: false,
    running_cost_manual_cents: null,
    running_cost_manual_year_cents: null,
    transaction_count: 0,
    rule_count: 0,
    ...overrides,
  }
}

const categories = [
  category({ id: 1, name: 'Wohnen', sort_order: 2 }),
  category({ id: 2, name: 'Lebenshaltung', sort_order: 1 }),
  category({ id: 3, name: 'Miete', parent_id: 1 }),
  category({ id: 4, name: 'Lebensmittel', parent_id: 2 }),
  category({ id: 5, name: 'Alt', parent_id: 2, archived: true }),
]

describe('categories', () => {
  it('ordnet Haupt- und Unterkategorien und blendet archivierte aus', () => {
    const tree = categoryTree(categories)
    expect(tree.map((g) => [g.main.name, g.children.map((c) => c.name)])).toEqual([
      ['Lebenshaltung', ['Lebensmittel']],
      ['Wohnen', ['Miete']],
    ])
  })

  it('beschriftet Unterkategorien mit ihrer Hauptkategorie', () => {
    expect(categoryLabel(categories, 3)).toBe('Wohnen › Miete')
    expect(categoryLabel(categories, 1)).toBe('Wohnen')
    expect(categoryLabel(categories, null)).toBe('')
  })
})
