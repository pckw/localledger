import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { mockApi } from '../test/fetchMock'
import { renderWithClient } from '../test/render'
import { App } from './App'

function renderApp() {
  return renderWithClient(<App />)
}

const account = {
  id: 1,
  name: 'Girokonto',
  account_number: '999999999',
  balance_cents: 523535,
  balance_date: '2026-12-19',
  currency: 'EUR',
  holder: null,
  transaction_count: 0,
}

describe('App', () => {
  it('startet mit der Auswertung und wechselt zum Import', async () => {
    mockApi({
      'GET /api/accounts': () => [account],
      'GET /api/transactions?limit=1': () => ({ items: [], total: 0, limit: 1, offset: 0 }),
      'GET /api/imports': () => [],
    })

    renderApp()

    expect(screen.getByRole('button', { name: 'Auswertung' }).getAttribute('aria-current')).toBe(
      'page',
    )
    expect(await screen.findByText(/5\.235,35\s€ am 19\.12\.2026/)).toBeDefined()
    // Without transactions the report points to the import.
    fireEvent.click(await screen.findByRole('button', { name: 'Zum Import' }))
    expect(screen.getByRole('heading', { name: 'Import' })).toBeDefined()
    expect(screen.getByRole('button', { name: 'Import' }).getAttribute('aria-current')).toBe(
      'page',
    )
  })

  it('behält einen begonnenen Finanzblick-Import beim Wechsel der Ansicht', async () => {
    const { calls } = mockApi({
      'GET /api/accounts': () => [],
      'GET /api/transactions?limit=1': () => ({ items: [], total: 0, limit: 1, offset: 0 }),
      'GET /api/imports': () => [],
      'GET /api/categories': () => [],
      'GET /api/rules': () => [],
      'POST /api/imports/finanzblick/preview': () => ({
        preview_id: 'f1',
        accounts: [{ account: 'DE00', row_count: 1, matches_app_account: false }],
        selected_account: 'DE00',
        app_account_number: null,
        needs_account_confirmation: false,
        new_count: 1,
        duplicate_count: 0,
        other_source_count: 0,
        split_count: 0,
        period_start: '2026-01-02',
        period_end: '2026-01-02',
        errors: [],
        categories: [
          {
            parent: 'Freizeit',
            name: 'Gastro',
            count: 1,
            total_cents: -500,
            suggested_category_id: null,
            suggested_kind: 'expense',
          },
        ],
        problems: [],
        can_commit: true,
      }),
    })
    const open = (name: string) => {
      fireEvent.click(screen.getByRole('button', { name }))
    }

    renderApp()
    open('Import')
    open('Finanzblick')
    fireEvent.change(screen.getByLabelText('Datei auswählen …'), {
      target: { files: [new File(['x'], 'Buchungsliste.csv')] },
    })
    const name = 'Name der neuen Kategorie für Freizeit › Gastro'
    fireEvent.change(await screen.findByLabelText(name), { target: { value: 'Restaurant' } })

    // Another view and the other import source, then back.
    open('Kategorien & Regeln')
    expect(screen.queryByRole('heading', { name: 'Import' })).toBeNull()
    open('Import')
    open('Bank-Export')
    open('Finanzblick')

    expect(screen.getByLabelText<HTMLInputElement>(name).value).toBe('Restaurant')
    expect(calls.filter((c) => c.key.startsWith('POST'))).toHaveLength(1)
  })

  it('behält Zeitraum und Filter beim Wechsel der Ansicht', async () => {
    const category = { id: 1, name: 'Wohnen', parent_id: null, kind: 'expense', archived: false }
    const row = { category_id: 1, name: 'Wohnen', total_cents: -100, count: 1, share: 1, children: [] }
    const report = (start: string, end: string) => ({
      period: { start, end },
      include_transfers: false,
      income_cents: 0,
      expense_cents: -100,
      transfer_cents: 0,
      balance_cents: -100,
      expenses: [row],
      income: [],
      transfers: [],
    })
    mockApi({
      'GET /api/accounts': () => [account],
      'GET /api/transactions?limit=1': () => ({ items: [{ booking_date: '2026-12-17' }], total: 1 }),
      'GET /api/reports/by-category?from=2026-12-01&to=2026-12-31&include_transfers=false': () =>
        report('2026-12-01', '2026-12-31'),
      'GET /api/reports/by-category?from=2026-01-01&to=2026-12-31&include_transfers=false': () =>
        report('2026-01-01', '2026-12-31'),
      'GET /api/categories': () => [category],
      'GET /api/rules': () => [],
    })
    const open = (name: string) => {
      fireEvent.click(screen.getByRole('button', { name }))
    }

    renderApp()
    fireEvent.click(await screen.findByRole('button', { name: 'Jahr' }))
    const expenses = await screen.findByRole('region', { name: 'Ausgaben' })
    fireEvent.click(within(expenses).getByRole('button', { name: 'Wohnen' }))

    // The list keeps the filter of the drill-down ...
    expect((await screen.findByLabelText<HTMLInputElement>('Von')).value).toBe('2026-01-01')
    open('Kategorien & Regeln')
    open('Umsätze')
    expect(screen.getByLabelText<HTMLInputElement>('Von').value).toBe('2026-01-01')

    // ... until it is reset, and the report keeps its period.
    open('Filter zurücksetzen')
    expect(screen.getByLabelText<HTMLInputElement>('Von').value).toBe('')
    open('‹ Zurück zur Auswertung')
    expect(screen.getByRole('button', { name: 'Jahr' }).getAttribute('aria-pressed')).toBe('true')
  })

  it('zeigt die Zahl offener Umsätze und führt zu ihren Gruppen', async () => {
    mockApi({
      'GET /api/accounts': () => [account],
      'GET /api/transactions?limit=1': () => ({ items: [], total: 0 }),
      'GET /api/transactions?uncategorized=true&limit=1': () => ({ items: [], total: 59 }),
      'GET /api/categories': () => [],
      'GET /api/transactions/by-counterparty?uncategorized=true': () => [],
    })

    renderApp()
    fireEvent.click(await screen.findByRole('button', { name: /^59 Umsätze ohne Kategorie/ }))

    expect(
      (await screen.findByRole('button', { name: 'Nach Gegenpartei' })).getAttribute('aria-pressed'),
    ).toBe('true')
    expect(screen.getByLabelText<HTMLSelectElement>('Kategorie').value).toBe('none')
  })

  it('meldet fehlende Verbindung zum Backend', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))))

    renderApp()

    expect(await screen.findByText(/Keine Verbindung zum Backend/)).toBeDefined()
  })
})
