import { fireEvent, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { Schemas } from '../../api/types'
import { mockApi } from '../../test/fetchMock'
import { renderWithClient } from '../../test/render'
import { ReportPage } from './ReportPage'

// ECharts needs a real layout; the chart itself is replaced by a button.
vi.mock('../../components/EChart', () => ({
  EChart: ({ label, onSelectIndex }: { label: string; onSelectIndex: (index: number) => void }) => (
    <button
      type="button"
      onClick={() => {
        onSelectIndex(0)
      }}
    >
      Diagramm {label}
    </button>
  ),
}))

function month(month: number): Schemas['MonthRowOut'] {
  return {
    year: 2026,
    month,
    income_cents: 345678,
    expense_cents: -132317,
    transfer_cents: 0,
    balance_cents: 213361,
    expenses_by_main_category: [
      { category_id: 1, total_cents: -125000 },
      { category_id: null, total_cents: -7317 },
    ],
    income_by_main_category: [{ category_id: 7, total_cents: 345678 }],
    expenses_by_category: [
      { category_id: 9, total_cents: -120000 },
      { category_id: 10, total_cents: -5000 },
      { category_id: null, total_cents: -7317 },
    ],
    income_by_category: [{ category_id: 7, total_cents: 345678 }],
  }
}

function row(overrides: Partial<Schemas['ReportRowOut']>): Schemas['ReportRowOut'] {
  return {
    category_id: 1,
    name: 'Wohnen',
    color: null,
    total_cents: -125000,
    count: 1,
    share: 0.9,
    previous_cents: -125000,
    previous_year_cents: -120000,
    direct_cents: 0,
    children: [],
    ...overrides,
  }
}

function report(from: string, to: string): Schemas['CategoryReportOut'] {
  return {
    period: { start: from, end: to },
    previous_period: { start: '2026-11-01', end: '2026-11-30' },
    previous_year_period: { start: '2025-12-01', end: '2025-12-31' },
    include_transfers: false,
    income_cents: 345678,
    expense_cents: -132317,
    balance_cents: 213361,
    expenses: [
      row({
        children: [row({ category_id: 9, name: 'Miete', previous_cents: -100000 })],
      }),
      row({
        category_id: null,
        name: 'Unkategorisiert',
        total_cents: -7317,
        count: 3,
        share: 0.1,
        previous_cents: 0,
        previous_year_cents: 0,
      }),
    ],
    income: [row({ category_id: 7, name: 'Einnahmen', total_cents: 345678, share: 1 })],
    transfers: [],
    expense_totals: { current: -132317, previous: -125000, previous_year: -120000 },
    income_totals: { current: 345678, previous: 345678, previous_year: 300000 },
    transfer_totals: { current: 0, previous: 0, previous_year: 0 },
  }
}

const NEWEST = 'GET /api/transactions?limit=1'
const DECEMBER =
  'GET /api/reports/by-category?from=2026-12-01&to=2026-12-31&include_transfers=false'

describe('ReportPage', () => {
  it('zeigt den Monat des neuesten Umsatzes mit Kennzahlen und Kategorien', async () => {
    const navigate = vi.fn()
    mockApi({
      [NEWEST]: () => ({
        items: [{ booking_date: '2026-12-17' }],
        total: 1,
        limit: 1,
        offset: 0,
      }),
      [DECEMBER]: () => report('2026-12-01', '2026-12-31'),
      'GET /api/reports/by-category?from=2026-11-01&to=2026-11-30&include_transfers=false': () =>
        report('2026-11-01', '2026-11-30'),
    })

    renderWithClient(<ReportPage />, { navigate })

    expect(await screen.findByText('Dezember 2026')).toBeDefined()
    const expenses = await screen.findByRole('region', { name: 'Ausgaben' })
    expect(within(expenses).getAllByText(/^-1\.250,00\s€$/, { selector: 'td' }).length).toBeGreaterThan(0)
    // Uncategorized expenses are new compared to the previous period and year.
    expect(within(expenses).getAllByText(/^0,00\s€ \(neu\)$/)).toHaveLength(2)

    // Expand the main category.
    fireEvent.click(within(expenses).getByRole('button', { name: 'Wohnen aufklappen' }))
    expect(within(expenses).getByRole('button', { name: 'Miete' })).toBeDefined()

    // Drill-down into the transaction list.
    fireEvent.click(within(expenses).getByRole('button', { name: 'Unkategorisiert' }))
    expect(navigate).toHaveBeenCalledWith({
      view: 'transactions',
      mode: 'list',
      filter: { from: '2026-12-01', to: '2026-12-31', category: 'none', direction: 'expense' },
    })
    fireEvent.click(within(expenses).getByRole('button', { name: 'Miete' }))
    expect(navigate).toHaveBeenLastCalledWith({
      view: 'transactions',
      mode: 'list',
      filter: { from: '2026-12-01', to: '2026-12-31', category: 9 },
    })

    fireEvent.click(screen.getByRole('button', { name: 'Vorheriger Zeitraum' }))
    expect(await screen.findByText('November 2026')).toBeDefined()
  })

  it('wechselt auf Quartal und bezieht Umbuchungen ein', async () => {
    const { calls } = mockApi({
      [NEWEST]: () => ({ items: [{ booking_date: '2026-12-17' }], total: 1, limit: 1, offset: 0 }),
      [DECEMBER]: () => report('2026-12-01', '2026-12-31'),
      'GET /api/reports/by-category?from=2026-10-01&to=2026-12-31&include_transfers=false': () =>
        report('2026-10-01', '2026-12-31'),
      'GET /api/reports/by-category?from=2026-10-01&to=2026-12-31&include_transfers=true': () => ({
        ...report('2026-10-01', '2026-12-31'),
        include_transfers: true,
        transfers: [row({ category_id: 8, name: 'Umbuchungen', total_cents: -50000 })],
        transfer_totals: { current: -50000, previous: 0, previous_year: 0 },
      }),
    })

    renderWithClient(<ReportPage />)
    fireEvent.click(await screen.findByRole('button', { name: 'Quartal' }))
    expect(await screen.findByText('4. Quartal 2026')).toBeDefined()

    fireEvent.click(screen.getByLabelText('Umbuchungen einbeziehen'))
    expect(await screen.findByRole('region', { name: 'Umbuchungen' })).toBeDefined()
    expect(calls.some((c) => c.key.endsWith('include_transfers=true'))).toBe(true)
  })

  it('zeigt den Zeitverlauf und wählt einen Monat daraus aus', async () => {
    const { calls } = mockApi({
      [NEWEST]: () => ({ items: [{ booking_date: '2026-12-17' }], total: 1 }),
      [DECEMBER]: () => report('2026-12-01', '2026-12-31'),
      'GET /api/reports/monthly?from=2026-01-01&to=2026-12-31&include_transfers=false': () => [
        month(11),
        month(12),
      ],
      'GET /api/categories': () => [{ id: 1, name: 'Wohnen', color: null }],
    })

    renderWithClient(<ReportPage />)

    const timeline = await screen.findByRole('region', { name: 'Zeitverlauf' })
    expect(
      await within(timeline).findByRole('columnheader', { name: 'Einnahmen', hidden: true }),
    ).toBeDefined()

    fireEvent.click(within(timeline).getByRole('button', { name: 'Ausgaben nach Kategorie' }))
    expect(
      await within(timeline).findByRole('columnheader', { name: 'Wohnen', hidden: true }),
    ).toBeDefined()

    fireEvent.click(within(timeline).getByRole('button', { name: /^Diagramm/ }))
    expect(await screen.findByText('November 2026', { selector: ':not(button)' })).toBeDefined()
    expect(calls.map((c) => c.key)).toContain(
      'GET /api/reports/by-category?from=2026-11-01&to=2026-11-30&include_transfers=false',
    )
  })

  it('wählt alle Kategorien ab und an und zeigt bei einer die Unterkategorien', async () => {
    mockApi({
      [NEWEST]: () => ({ items: [{ booking_date: '2026-12-17' }], total: 1 }),
      [DECEMBER]: () => report('2026-12-01', '2026-12-31'),
      'GET /api/reports/monthly?from=2026-01-01&to=2026-12-31&include_transfers=false': () => [
        month(12),
      ],
      'GET /api/categories': () => [
        { id: 1, name: 'Wohnen', color: null, parent_id: null },
        { id: 9, name: 'Miete', color: null, parent_id: 1 },
        { id: 10, name: 'Strom', color: null, parent_id: 1 },
      ],
    })

    renderWithClient(<ReportPage />)
    const timeline = await screen.findByRole('region', { name: 'Zeitverlauf' })
    fireEvent.click(within(timeline).getByRole('button', { name: 'Ausgaben nach Kategorie' }))
    const chip = await within(timeline).findByRole('button', { name: 'Wohnen' })
    const columns = () =>
      within(timeline)
        .getAllByRole('columnheader', { hidden: true })
        .map((header) => header.textContent)
    expect(columns()).toEqual(['Monat', 'Wohnen', 'Unkategorisiert'])

    fireEvent.click(within(timeline).getByRole('button', { name: 'Alle abwählen' }))
    expect(columns()).toEqual(['Monat'])
    expect(within(timeline).getByText(/^Keine der Kategorien/)).toBeDefined()

    fireEvent.click(chip)
    expect(columns()).toEqual(['Monat', 'Miete', 'Strom'])
    expect(chip.getAttribute('aria-pressed')).toBe('true')
    expect(
      within(timeline).getByRole('button', { name: 'Diagramm Ausgaben nach Kategorie: Wohnen' }),
    ).toBeDefined()

    fireEvent.click(within(timeline).getByRole('button', { name: 'Alle auswählen' }))
    expect(columns()).toEqual(['Monat', 'Wohnen', 'Unkategorisiert'])
  })

  it('behält das Diagramm samt Zoom, wenn ein Zeitraum nicht geladen werden kann', async () => {
    mockApi({
      [NEWEST]: () => ({ items: [{ booking_date: '2026-12-17' }], total: 1 }),
      [DECEMBER]: () => report('2026-12-01', '2026-12-31'),
      'GET /api/reports/monthly?from=2026-01-01&to=2026-12-31&include_transfers=false': () => [
        month(12),
      ],
      'GET /api/categories': () => [],
    })

    renderWithClient(<ReportPage />)
    const chart = await screen.findByRole('button', { name: /^Diagramm/ })
    fireEvent.click(screen.getByRole('button', { name: 'Jahr' }))
    fireEvent.click(screen.getByRole('button', { name: 'Vorheriger Zeitraum' }))
    // Both the report and the timeline fail. The zoom lives in the mounted chart.
    expect(await screen.findAllByRole('alert')).toHaveLength(2)
    expect(screen.getByRole('button', { name: /^Diagramm/ })).toBe(chart)
  })

  it('wechselt zwischen Zeitraum und kumulierter Ansicht seit Jahresbeginn', async () => {
    const navigate = vi.fn()
    mockApi({
      [NEWEST]: () => ({ items: [{ booking_date: '2026-11-17' }], total: 1 }),
      'GET /api/reports/by-category?from=2026-11-01&to=2026-11-30&include_transfers=false': () =>
        report('2026-11-01', '2026-11-30'),
      'GET /api/reports/by-category?from=2026-01-01&to=2026-11-30&include_transfers=false': () =>
        report('2026-01-01', '2026-11-30'),
      // The timeline shows December 2025 to November 2026 but loads from January 2025.
      'GET /api/reports/monthly?from=2025-01-01&to=2026-11-30&include_transfers=false': () => [
        { ...month(11), year: 2025 },
        { ...month(12), year: 2025 },
        month(1),
        month(2),
      ],
      'GET /api/categories': () => [{ id: 7, name: 'Gehalt', color: null }],
    })

    renderWithClient(<ReportPage />, { navigate })
    const timeline = await screen.findByRole('region', { name: 'Zeitverlauf' })
    fireEvent.click(within(timeline).getByRole('button', { name: 'Einnahmen nach Kategorie' }))
    await within(timeline).findByRole('columnheader', { name: 'Gehalt', hidden: true })
    const incomeValues = () =>
      within(timeline)
        .getAllByRole('cell', { hidden: true })
        .map((cell) => cell.textContent.replace(/\s/g, ' '))
    expect(incomeValues()).toEqual(['3.456,78 €', '3.456,78 €', '3.456,78 €'])

    fireEvent.click(screen.getByRole('button', { name: 'Kumuliert' }))
    expect(await screen.findByText(/Aufsummiert seit Jahresbeginn/)).toBeDefined()
    expect(incomeValues()).toEqual(['6.913,56 €', '3.456,78 €', '6.913,56 €'])
    expect(screen.queryByRole('columnheader', { name: 'Vorzeitraum' })).toBeNull()

    const expenses = screen.getByRole('region', { name: 'Ausgaben' })
    for (const tableRow of within(expenses).getAllByRole('row')) {
      expect(tableRow.children).toHaveLength(6)
    }
    fireEvent.click(within(expenses).getByRole('button', { name: 'Wohnen' }))
    expect(navigate).toHaveBeenCalledWith({
      view: 'transactions',
      mode: 'list',
      filter: { from: '2026-01-01', to: '2026-11-30', category: 1 },
    })

    fireEvent.click(screen.getByRole('button', { name: 'Zeitraum' }))
    expect(await screen.findAllByRole('columnheader', { name: 'Vorzeitraum' })).toHaveLength(2)
    expect(incomeValues()).toEqual(['3.456,78 €', '3.456,78 €', '3.456,78 €'])
  })

  it('behält Zeitraum und Diagramm beim Blick auf die laufenden Kosten', async () => {
    mockApi({
      [NEWEST]: () => ({ items: [{ booking_date: '2026-12-17' }], total: 1 }),
      [DECEMBER]: () => report('2026-12-01', '2026-12-31'),
      'GET /api/reports/monthly?from=2026-01-01&to=2026-12-31&include_transfers=false': () => [
        month(12),
      ],
      'GET /api/categories': () => [],
      'GET /api/reports/running-costs?months=12': () => ({
        period: { start: '2026-01-01', end: '2026-11-30' },
        months: 11,
        available_months: 11,
        first_booking_date: '2025-12-05',
        last_booking_date: '2026-12-17',
        has_categories: false,
        monthly_cents: 0,
        yearly_cents: 0,
        rows: [],
      }),
    })

    renderWithClient(<ReportPage />)
    const chart = await screen.findByRole('button', { name: /^Diagramm/ })
    fireEvent.click(screen.getByRole('button', { name: 'Laufende Kosten' }))
    expect(await screen.findByText('01.01.2026 bis 30.11.2026')).toBeDefined()
    expect(screen.queryByRole('button', { name: /^Diagramm/ })).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Übersicht' }))
    expect(screen.getByRole('button', { name: /^Diagramm/ })).toBe(chart)
    expect(screen.queryByText(/^Auswertungszeitraum/)).toBeNull()
  })
})
