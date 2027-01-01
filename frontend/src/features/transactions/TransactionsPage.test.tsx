import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { Schemas } from '../../api/types'
import { mockApi } from '../../test/fetchMock'
import { renderWithClient } from '../../test/render'
import { TransactionsPage } from './TransactionsPage'

const categories: Schemas['CategoryOut'][] = [
  { id: 1, name: 'Lebenshaltung', parent_id: null, kind: 'expense', color: null, sort_order: 1, archived: false, running_cost: false, running_cost_manual_cents: null, running_cost_manual_year_cents: null, transaction_count: 0, rule_count: 0 },
  { id: 2, name: 'Lebensmittel', parent_id: 1, kind: 'expense', color: null, sort_order: 1, archived: false, running_cost: false, running_cost_manual_cents: null, running_cost_manual_year_cents: null, transaction_count: 0, rule_count: 0 },
  { id: 3, name: 'Freizeit', parent_id: null, kind: 'expense', color: null, sort_order: 2, archived: false, running_cost: false, running_cost_manual_cents: null, running_cost_manual_year_cents: null, transaction_count: 0, rule_count: 0 },
]

function transaction(overrides: Partial<Schemas['TransactionOut']>): Schemas['TransactionOut'] {
  return {
    id: 1,
    account_id: 1,
    booking_date: '2026-12-17',
    value_date: '2026-12-17',
    counterparty: 'REWE Markt GmbH',
    counterparty_iban: null,
    booking_text: 'Lastschrift',
    purpose: 'VISA Hamburg',
    amount_cents: -3617,
    currency: 'EUR',
    category_id: 2,
    category_source: 'rule',
    rule_id: 3,
    note: null,
    split_parent_id: null,
    split_total_cents: null,
    ...overrides,
  }
}

const rewe = transaction({})
const cafe = transaction({
  id: 2,
  counterparty: 'Café Muster',
  amount_cents: -350,
  category_id: null,
  category_source: 'none',
})

function page(items: Schemas['TransactionOut'][]) {
  return { items, total: items.length, limit: 100, offset: 0 }
}

const LIST = 'GET /api/transactions?limit=100&offset=0'

describe('TransactionsPage', () => {
  it('zeigt Umsätze und ändert die Kategorie inline', async () => {
    const { calls } = mockApi({
      'GET /api/categories': () => categories,
      [LIST]: () => page([rewe, cafe]),
      'PATCH /api/transactions/2': () => ({ ...cafe, category_id: 3, category_source: 'manual' }),
    })

    renderWithClient(<TransactionsPage />)

    const row = (await screen.findByText('REWE Markt GmbH')).closest('tr')
    expect(row).not.toBeNull()
    expect(within(row as HTMLElement).getByText('Regel')).toBeDefined()
    expect(within(row as HTMLElement).getByText(/-36,17/)).toBeDefined()

    fireEvent.change(screen.getByLabelText('Kategorie für Café Muster am 17.12.2026'), {
      target: { value: '3' },
    })

    await waitFor(() => {
      const patch = calls.find((c) => c.key === 'PATCH /api/transactions/2')
      expect(patch?.init?.body).toBe(JSON.stringify({ category_id: 3 }))
    })
    // The list is reloaded afterwards.
    await waitFor(() => {
      expect(calls.filter((c) => c.key === LIST).length).toBeGreaterThan(1)
    })
  })

  it('entfernt die Markierung „manuell“', async () => {
    const manual = { ...rewe, category_source: 'manual' as const }
    const { calls } = mockApi({
      'GET /api/categories': () => categories,
      [LIST]: () => page([manual]),
      'PATCH /api/transactions/1': () => ({ ...rewe, category_source: 'kept' }),
    })

    renderWithClient(<TransactionsPage />)
    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Markierung „manuell“ bei REWE Markt GmbH entfernen',
      }),
    )

    await waitFor(() => {
      const patch = calls.find((c) => c.key === 'PATCH /api/transactions/1')
      expect(patch?.init?.body).toBe(JSON.stringify({ reset_category: true }))
    })
  })

  it('ordnet ausgewählte Umsätze gesammelt zu', async () => {
    const { calls } = mockApi({
      'GET /api/categories': () => categories,
      [LIST]: () => page([rewe, cafe]),
      'POST /api/transactions/bulk-categorize': () => ({ count: 2 }),
    })

    renderWithClient(<TransactionsPage />)
    fireEvent.click(await screen.findByLabelText('Alle Umsätze dieser Seite auswählen'))

    const bar = screen.getByRole('form', { name: 'Sammelzuordnung' })
    expect(within(bar).getByText('2 Umsätze ausgewählt')).toBeDefined()
    fireEvent.change(within(bar).getByLabelText('Kategorie für die Auswahl'), {
      target: { value: '2' },
    })
    fireEvent.click(within(bar).getByRole('button', { name: 'Zuordnen' }))

    await waitFor(() => {
      const bulk = calls.find((c) => c.key === 'POST /api/transactions/bulk-categorize')
      expect(bulk?.init?.body).toBe(JSON.stringify({ transaction_ids: [1, 2], category_id: 2 }))
    })
    await waitFor(() => {
      expect(screen.queryByRole('form', { name: 'Sammelzuordnung' })).toBeNull()
    })
  })

  it('zeigt die Herkunft nur bei Regel und manuell', async () => {
    mockApi({
      'GET /api/categories': () => categories,
      [LIST]: () =>
        page([
          transaction({ category_source: 'kept' }),
          transaction({ id: 2, counterparty: 'Café Muster', category_source: 'rule', rule_id: 7 }),
        ]),
    })

    renderWithClient(<TransactionsPage />)

    expect(await screen.findByText('Regel')).toBeDefined()
    expect(screen.queryByRole('button', { name: /manuell/ })).toBeNull()
  })

  it('löscht ausgewählte Umsätze nach Rückfrage', async () => {
    const confirm = vi.fn<(message: string) => boolean>(() => true)
    vi.stubGlobal('confirm', confirm)
    const { calls } = mockApi({
      'GET /api/categories': () => categories,
      [LIST]: () => page([rewe, cafe]),
      'POST /api/transactions/delete': () => ({ count: 1 }),
    })

    renderWithClient(<TransactionsPage />)
    fireEvent.click(await screen.findByLabelText(new RegExp(`^${rewe.counterparty} am .* auswählen$`)))
    const bar = screen.getByRole('form', { name: 'Sammelzuordnung' })
    fireEvent.click(within(bar).getByRole('button', { name: 'Löschen' }))

    expect(confirm.mock.calls[0]?.[0]).toMatch(/^1 Umsatz löschen\?/)
    await waitFor(() => {
      const request = calls.find((c) => c.key === 'POST /api/transactions/delete')
      expect(request?.init?.body).toBe(JSON.stringify({ transaction_ids: [1] }))
    })
  })

  it('löscht nichts ohne Bestätigung', async () => {
    vi.stubGlobal('confirm', vi.fn(() => false))
    const { calls } = mockApi({
      'GET /api/categories': () => categories,
      [LIST]: () => page([rewe, cafe]),
    })

    renderWithClient(<TransactionsPage />)
    fireEvent.click(await screen.findByLabelText('Alle Umsätze dieser Seite auswählen'))
    fireEvent.click(screen.getByRole('button', { name: 'Löschen' }))

    expect(calls.some((c) => c.key === 'POST /api/transactions/delete')).toBe(false)
  })

  it('teilt eine Buchung auf und setzt den Rest ein', async () => {
    const { calls } = mockApi({
      'GET /api/categories': () => categories,
      [LIST]: () => page([rewe]),
      'GET /api/transactions/1/split': () => ({ original: rewe, parts: [] }),
      'PUT /api/transactions/1/split': () => ({ original: rewe, parts: [] }),
    })

    renderWithClient(<TransactionsPage />)
    fireEvent.click(await screen.findByRole('button', { name: 'Aufteilen …' }))

    const editor = await screen.findByRole('form', { name: /aufteilen: REWE Markt GmbH/ })
    const save = within(editor).getByRole('button', { name: 'Aufteilung speichern' })
    fireEvent.change(within(editor).getByLabelText('Betrag für Teil 1'), {
      target: { value: '26,17' },
    })
    expect(within(editor).getByRole('status').textContent).toMatch(/Noch zu verteilen: -10,00/)
    expect(save).toHaveProperty('disabled', true)

    fireEvent.click(within(editor).getByRole('button', { name: 'Rest für Teil 2 einsetzen' }))
    fireEvent.change(within(editor).getByLabelText('Kategorie für Teil 2'), {
      target: { value: '3' },
    })
    fireEvent.click(save)

    await waitFor(() => {
      const put = calls.find((c) => c.key === 'PUT /api/transactions/1/split')
      expect(put?.init?.body).toBe(
        JSON.stringify({
          parts: [
            { id: null, amount_cents: -2617, category_id: 2, note: null },
            { id: null, amount_cents: -1000, category_id: 3, note: null },
          ],
        }),
      )
    })
    await waitFor(() => {
      expect(screen.queryByRole('form', { name: /aufteilen/ })).toBeNull()
    })
  })

  it('zeigt Teile mit dem ganzen Betrag und hebt die Aufteilung auf', async () => {
    vi.stubGlobal('confirm', vi.fn(() => true))
    const parts = [
      transaction({ id: 8, amount_cents: -2617, split_parent_id: 1, split_total_cents: -3617 }),
      transaction({ id: 9, amount_cents: -1000, split_parent_id: 1, split_total_cents: -3617 }),
    ]
    const { calls } = mockApi({
      'GET /api/categories': () => categories,
      [LIST]: () => page(parts),
      'GET /api/transactions/9/split': () => ({ original: rewe, parts }),
      'DELETE /api/transactions/1/split': () => undefined,
    })

    renderWithClient(<TransactionsPage />)
    expect(await screen.findAllByText(/Teil von -36,17/)).toHaveLength(2)
    fireEvent.click(screen.getAllByRole('button', { name: 'Aufteilung …' })[1])

    expect(await screen.findByLabelText('Betrag für Teil 1')).toHaveProperty('value', '26,17')
    fireEvent.click(screen.getByRole('button', { name: 'Aufteilung aufheben' }))
    await waitFor(() => {
      expect(calls.some((c) => c.key === 'DELETE /api/transactions/1/split')).toBe(true)
    })
  })

  it('gruppiert nach Gegenpartei und zeigt die Umsätze einer Gruppe', async () => {
    mockApi({
      'GET /api/categories': () => categories,
      'GET /api/transactions/by-counterparty?uncategorized=true': () => [
        {
          counterparty: 'Café Muster',
          count: 2,
          total_cents: -700,
          uncategorized_count: 2,
          first_date: '2026-12-16',
          last_date: '2026-12-16',
        },
      ],
      'GET /api/transactions?uncategorized=true&counterparty=Caf%C3%A9+Muster&limit=100&offset=0':
        () => page([cafe]),
    })

    renderWithClient(
      <TransactionsPage initialFilter={{ category: 'none' }} initialMode="groups" />,
    )

    const row = (await screen.findByText('Café Muster')).closest('tr') as HTMLElement
    expect(within(row).getByText(/-7,00/)).toBeDefined()
    fireEvent.click(within(row).getByRole('button', { name: 'Umsätze zeigen' }))

    expect(await screen.findByLabelText('Kategorie für Café Muster am 17.12.2026')).toBeDefined()
    expect(screen.getByText('Gegenpartei:')).toBeDefined()
  })

  it('macht eine Zuordnung rückgängig', async () => {
    const { calls } = mockApi({
      'GET /api/categories': () => categories,
      [LIST]: () => page([cafe]),
      'PATCH /api/transactions/2': () => cafe,
    })

    renderWithClient(<TransactionsPage />)
    fireEvent.change(await screen.findByLabelText('Kategorie für Café Muster am 17.12.2026'), {
      target: { value: '3' },
    })
    expect(await screen.findByText('Café Muster: Freizeit zugeordnet')).toBeDefined()
    fireEvent.click(screen.getByRole('button', { name: 'Rückgängig' }))

    await waitFor(() => {
      const bodies = calls.filter((c) => c.key.startsWith('PATCH')).map((c) => c.init?.body)
      expect(bodies).toEqual([
        JSON.stringify({ category_id: 3 }),
        JSON.stringify({ category_id: null }),
        JSON.stringify({ reset_category: true }),
      ])
    })
    await waitFor(() => {
      expect(screen.queryByText('Café Muster: Freizeit zugeordnet')).toBeNull()
    })
  })

  it('bietet keine zweite Regel an, wenn schon eine zutrifft', async () => {
    mockApi({
      'GET /api/categories': () => categories,
      [LIST]: () => page([rewe]),
      'PATCH /api/transactions/1': () => rewe,
    })

    renderWithClient(<TransactionsPage />)
    fireEvent.change(await screen.findByLabelText('Kategorie für REWE Markt GmbH am 17.12.2026'), {
      target: { value: '3' },
    })
    expect(await screen.findByRole('button', { name: 'Rückgängig' })).toBeDefined()
    expect(screen.queryByRole('button', { name: /^Für alle/ })).toBeNull()
  })

  it('ordnet eine ganze Gegenpartei mit einer Regel zu und nimmt sie zurück', async () => {
    const previous = [
      { transaction_id: 2, category_id: null, rule_id: null },
      { transaction_id: 5, category_id: null, rule_id: null },
    ]
    const { calls } = mockApi({
      'GET /api/categories': () => categories,
      'GET /api/transactions/by-counterparty?uncategorized=true': () => [
        {
          counterparty: 'Café Muster',
          count: 2,
          total_cents: -700,
          uncategorized_count: 2,
          first_date: '2026-12-16',
          last_date: '2026-12-16',
        },
      ],
      'POST /api/rules/create-and-apply': () => ({
        rule: { id: 7, name: 'Café Muster', category_id: 3 },
        previous,
      }),
      'POST /api/rules/7/revert': () => ({ count: 2 }),
    })

    renderWithClient(
      <TransactionsPage initialFilter={{ category: 'none' }} initialMode="groups" />,
    )
    fireEvent.change(await screen.findByLabelText('Kategorie für alle Umsätze von Café Muster'), {
      target: { value: '3' },
    })

    expect(
      await screen.findByText('Regel „Café Muster“ angelegt: 2 Umsätze unter Freizeit eingeordnet'),
    ).toBeDefined()
    fireEvent.click(screen.getByRole('button', { name: 'Rückgängig' }))
    await waitFor(() => {
      const revert = calls.find((c) => c.key === 'POST /api/rules/7/revert')
      expect(revert?.init?.body).toBe(JSON.stringify({ previous }))
    })
  })

  it('erstellt eine Regel aus einem Umsatz, testet und wendet sie an', async () => {
    const suggestion = {
      name: 'REWE Markt GmbH',
      category_id: 2,
      priority: 100,
      active: true,
      created_from_transaction_id: 1,
      conditions: [
        { field: 'counterparty', operator: 'equals', value: 'REWE Markt GmbH' },
        { field: 'direction', operator: 'is', value: 'expense' },
      ],
    }
    const { calls } = mockApi({
      'GET /api/categories': () => categories,
      [LIST]: () => page([rewe]),
      'GET /api/rules/suggest?transaction_id=1': () => suggestion,
      'POST /api/rules/test': () => ({
        matching_count: 12,
        would_change_count: 3,
        sample_transaction_ids: [1],
      }),
      'POST /api/rules': () => ({ ...suggestion, id: 7 }),
      'POST /api/rules/apply': () => ({ count: 3 }),
    })

    renderWithClient(<TransactionsPage />)
    fireEvent.click(await screen.findByRole('button', { name: 'Regel …' }))

    expect(await screen.findByRole('heading', { name: 'Regel erstellen' })).toBeDefined()
    fireEvent.change(screen.getByLabelText('Vergleich für Bedingung 1'), {
      target: { value: 'starts_with' },
    })
    fireEvent.change(screen.getByLabelText('Wert für Bedingung 1'), { target: { value: 'REWE' } })

    fireEvent.click(screen.getByRole('button', { name: 'Testen' }))
    expect(await screen.findByText(/Trifft 12 Umsätze\. Bei 3 davon/)).toBeDefined()

    fireEvent.click(screen.getByRole('button', { name: 'Speichern und anwenden' }))
    expect(await screen.findByText(/3 Umsätze wurden neu zugeordnet/)).toBeDefined()

    const saved = calls.find((c) => c.key === 'POST /api/rules')
    const body = saved?.init?.body
    expect(typeof body === 'string' ? JSON.parse(body) : null).toMatchObject({
      name: 'REWE Markt GmbH',
      category_id: 2,
      conditions: [
        { field: 'counterparty', operator: 'starts_with', value: 'REWE' },
        { field: 'direction', operator: 'is', value: 'expense' },
      ],
    })
    expect(calls.some((c) => c.key === 'POST /api/rules/apply')).toBe(true)
  })
})
