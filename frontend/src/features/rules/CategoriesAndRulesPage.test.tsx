import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { Schemas } from '../../api/types'
import { mockApi } from '../../test/fetchMock'
import { renderWithClient } from '../../test/render'
import { CategoriesAndRulesPage } from './CategoriesAndRulesPage'

function category(overrides: Partial<Schemas['CategoryOut']> & { id: number; name: string }) {
  return {
    parent_id: null,
    kind: 'expense' as const,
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
  category({ id: 1, name: 'Lebenshaltung', sort_order: 1, transaction_count: 3 }),
  category({ id: 2, name: 'Lebensmittel', parent_id: 1, transaction_count: 3, rule_count: 1 }),
  category({ id: 3, name: 'Freizeit', sort_order: 2 }),
  category({ id: 4, name: 'Hobby', parent_id: 3 }),
]

const rules: Schemas['RuleOut'][] = [
  {
    id: 10,
    name: 'REWE',
    category_id: 2,
    priority: 1,
    active: true,
    created_from_transaction_id: null,
    conditions: [{ field: 'counterparty', operator: 'contains', value: 'rewe' }],
  },
  {
    id: 11,
    name: 'Kino',
    category_id: 4,
    priority: 2,
    active: false,
    created_from_transaction_id: null,
    conditions: [
      { field: 'purpose', operator: 'contains', value: 'kino' },
      { field: 'amount', operator: 'between', value: '500:2500' },
    ],
  },
]

const account = {
  id: 1,
  name: 'Girokonto',
  account_number: '999999999',
  holder: null,
  currency: 'EUR',
  transaction_count: 7,
  balance_cents: null,
  balance_date: null,
}

function bodyOf(calls: { key: string; init: RequestInit | undefined }[], key: string): unknown {
  const body = calls.find((c) => c.key === key)?.init?.body
  return typeof body === 'string' ? JSON.parse(body) : undefined
}

const base = {
  'GET /api/categories': () => categories,
  'GET /api/rules': () => rules,
  'GET /api/accounts': () => [account],
}

describe('CategoriesAndRulesPage', () => {
  it('öffnet das Regel-Formular als Seitenleiste und gibt den Fokus zurück', async () => {
    mockApi(base)
    renderWithClient(<CategoriesAndRulesPage />)
    const edit = (await screen.findAllByRole('button', { name: 'Bearbeiten' }))[1]
    edit.focus()
    fireEvent.click(edit)

    const drawer = screen.getByRole('dialog', { name: 'Regel „Kino“ bearbeiten' })
    const name = within(drawer).getByLabelText('Name')
    expect(document.activeElement).toBe(name)

    fireEvent.keyDown(name, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(document.activeElement).toBe(edit)
  })

  it('zeigt Regeln in Reihenfolge und verschiebt sie', async () => {
    const { calls } = mockApi({
      ...base,
      'POST /api/rules/reorder': () => [rules[1], rules[0]],
      'POST /api/rules/apply': () => ({ count: 2 }),
    })

    renderWithClient(<CategoriesAndRulesPage />)

    const list = await screen.findByRole('list')
    const items = within(list).getAllByRole('listitem')
    expect(items.map((item) => within(item).getByRole('strong').textContent)).toEqual([
      'REWE',
      'Kino',
    ])
    expect(
      within(items[1]).getByText(/Verwendungszweck enthält „kino“ und Betrag zwischen 5,00\s€ und 25,00\s€ → Freizeit › Hobby/),
    ).toBeDefined()

    fireEvent.click(screen.getByRole('button', { name: 'Kino nach oben' }))
    await waitFor(() => {
      expect(bodyOf(calls, 'POST /api/rules/reorder')).toEqual({ rule_ids: [11, 10] })
    })
    await waitFor(() => {
      expect(calls.some((c) => c.key === 'POST /api/rules/apply')).toBe(true)
    })
  })

  it('verschiebt Regeln per Drag & Drop', async () => {
    const { calls } = mockApi({
      ...base,
      'POST /api/rules/reorder': () => [rules[1], rules[0]],
      'POST /api/rules/apply': () => ({ count: 0 }),
    })

    renderWithClient(<CategoriesAndRulesPage />)
    const items = within(await screen.findByRole('list')).getAllByRole('listitem')
    const dataTransfer = { setData: vi.fn(), effectAllowed: '' }
    fireEvent.dragStart(items[1], { dataTransfer })
    fireEvent.dragOver(items[0], { dataTransfer })
    fireEvent.drop(items[0], { dataTransfer })

    await waitFor(() => {
      expect(bodyOf(calls, 'POST /api/rules/reorder')).toEqual({ rule_ids: [11, 10] })
    })
  })

  it('legt eine Regel mit Betragsbedingung an und wendet sie an', async () => {
    const { calls } = mockApi({
      ...base,
      'POST /api/rules': () => ({ ...rules[0], id: 12, name: 'Streaming' }),
      'POST /api/rules/apply': () => ({ count: 4 }),
    })

    renderWithClient(<CategoriesAndRulesPage />)
    fireEvent.click(await screen.findByRole('button', { name: 'Neue Regel' }))

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Streaming' } })
    fireEvent.change(screen.getByLabelText('Wert für Bedingung 1'), {
      target: { value: 'netflix' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Bedingung hinzufügen' }))
    fireEvent.change(screen.getByLabelText('Feld für Bedingung 2'), { target: { value: 'amount' } })
    fireEvent.change(screen.getByLabelText('Wert für Bedingung 2'), { target: { value: '12,99' } })
    fireEvent.change(screen.getByLabelText('Dann Kategorie'), { target: { value: '4' } })
    fireEvent.click(screen.getByRole('button', { name: 'Speichern und anwenden' }))

    expect(await screen.findByText(/4 Umsätze wurden neu zugeordnet/)).toBeDefined()
    expect(bodyOf(calls, 'POST /api/rules')).toEqual({
      name: 'Streaming',
      category_id: 4,
      priority: 100,
      active: true,
      conditions: [
        { field: 'counterparty', operator: 'contains', value: 'netflix' },
        { field: 'amount', operator: 'equals', value: '1299' },
      ],
    })
  })

  it('löscht eine Regel nach Rückfrage', async () => {
    const confirm = vi.fn<(message: string) => boolean>(() => true)
    vi.stubGlobal('confirm', confirm)
    const { calls } = mockApi({ ...base, 'DELETE /api/rules/11': () => undefined })

    renderWithClient(<CategoriesAndRulesPage />)
    const items = within(await screen.findByRole('list')).getAllByRole('listitem')
    fireEvent.click(within(items[1]).getByRole('button', { name: 'Löschen' }))

    expect(confirm.mock.calls[0]?.[0]).toContain('behalten ihre Kategorie')
    await waitFor(() => {
      expect(calls.some((c) => c.key === 'DELETE /api/rules/11')).toBe(true)
    })
  })

  it('verwaltet Kategorien', async () => {
    const confirm = vi.fn<(message: string) => boolean>(() => true)
    vi.stubGlobal('confirm', confirm)
    const { calls } = mockApi({
      ...base,
      'POST /api/categories': () => category({ id: 5, name: 'Spenden' }),
      'PATCH /api/categories/2': () => categories[1],
      'DELETE /api/categories/4': () => undefined,
      'DELETE /api/categories/1': () => undefined,
    })

    renderWithClient(<CategoriesAndRulesPage />)
    fireEvent.click(await screen.findByRole('button', { name: 'Kategorien' }))

    const form = screen.getByRole('form', { name: 'Neue Hauptkategorie' })
    fireEvent.change(within(form).getByLabelText('Name'), { target: { value: ' Spenden ' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Anlegen' }))
    await waitFor(() => {
      expect(bodyOf(calls, 'POST /api/categories')).toEqual({ name: 'Spenden', kind: 'expense' })
    })

    const food = screen.getByText('Lebensmittel').closest('tr') as HTMLElement
    fireEvent.change(within(food).getByLabelText('Hauptkategorie von Lebensmittel'), {
      target: { value: '3' },
    })
    await waitFor(() => {
      expect(bodyOf(calls, 'PATCH /api/categories/2')).toEqual({ parent_id: 3 })
    })

    // Unused: deleted without asking.
    const hobby = screen.getByText('Hobby').closest('tr') as HTMLElement
    fireEvent.click(within(hobby).getByRole('button', { name: 'Löschen' }))
    await waitFor(() => {
      expect(calls.some((c) => c.key === 'DELETE /api/categories/4')).toBe(true)
    })
    expect(confirm).not.toHaveBeenCalled()

    // Used: a warning names what happens.
    const main = screen.getByText('Lebenshaltung', { ignore: 'option' }).closest('tr') as HTMLElement
    fireEvent.click(within(main).getByRole('button', { name: 'Löschen' }))
    const warning = confirm.mock.calls[0]?.[0] ?? ''
    expect(warning).toContain('Die Unterkategorie wird mitgelöscht.')
    expect(warning).toContain('6 Umsätze sind danach ohne Kategorie und für Regeln wieder frei.')
    expect(warning).toContain('1 Regel für diese Kategorie wird gelöscht.')
    await waitFor(() => {
      expect(calls.some((c) => c.key === 'DELETE /api/categories/1')).toBe(true)
    })
  })

  it('legt fest, welche Kategorien zu den laufenden Kosten zählen', async () => {
    const { calls } = mockApi({
      ...base,
      'GET /api/categories': () => [
        category({ id: 1, name: 'Wohnen', running_cost: true }),
        category({ id: 2, name: 'Renovierung', parent_id: 1 }),
      ],
      'PATCH /api/categories/2': () => category({ id: 2, name: 'Renovierung', parent_id: 1 }),
    })

    renderWithClient(<CategoriesAndRulesPage initialTab="categories" />)

    const box = (name: string) =>
      screen.getByLabelText<HTMLInputElement>(`${name} zu den laufenden Kosten zählen`)
    await screen.findByRole('columnheader', { name: 'Laufende Kosten' })
    expect([box('Wohnen').checked, box('Renovierung').checked]).toEqual([true, false])

    fireEvent.click(box('Renovierung'))
    await waitFor(() => {
      expect(bodyOf(calls, 'PATCH /api/categories/2')).toEqual({ running_cost: true })
    })
  })
})
