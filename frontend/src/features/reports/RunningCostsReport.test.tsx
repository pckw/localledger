import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { Schemas } from '../../api/types'
import { mockApi } from '../../test/fetchMock'
import { renderWithClient } from '../../test/render'
import { RunningCostsReport } from './RunningCostsReport'

function row(overrides: Partial<Schemas['RunningCostRowOut']>): Schemas['RunningCostRowOut'] {
  return {
    category_id: 1,
    name: 'Wohnen',
    kind: 'expense',
    color: null,
    monthly_cents: -120000,
    calculated_cents: -120000,
    yearly_cents: -1440000,
    calculated_year_cents: -1440000,
    manual: false,
    count: 3,
    partial: false,
    children: [],
    ...overrides,
  }
}

function costs(overrides: Partial<Schemas['RunningCostsOut']> = {}): Schemas['RunningCostsOut'] {
  return {
    period: { start: '2026-09-01', end: '2026-11-30' },
    months: 3,
    available_months: 3,
    first_booking_date: '2026-08-15',
    last_booking_date: '2026-12-03',
    has_categories: true,
    monthly_cents: -121000,
    yearly_cents: -1452000,
    rows: [
      row({ children: [row({ category_id: 9, name: 'Miete' })] }),
      row({
        category_id: 4,
        name: 'Freizeit',
        monthly_cents: -1000,
        calculated_cents: -1000,
        yearly_cents: -12000,
        calculated_year_cents: -12000,
        partial: true,
      }),
    ],
    ...overrides,
  }
}

const URL = 'GET /api/reports/running-costs?months='

describe('RunningCostsReport', () => {
  it('zeigt Mittelwerte je Kategorie und den genauen Zeitraum', async () => {
    const navigate = vi.fn()
    mockApi({ [`${URL}12`]: () => costs() })
    renderWithClient(<RunningCostsReport />, { navigate })

    expect(await screen.findByText('01.09.2026 bis 30.11.2026')).toBeDefined()
    expect(screen.getByText(/vom 15\.08\.2026 bis zum 03\.12\.2026/)).toBeDefined()
    // Only three months are available, so three are selected instead of twelve.
    expect(screen.getByRole<HTMLInputElement>('textbox').value).toBe('3')

    const table = screen.getByRole('table')
    expect(screen.queryByText('Summe im Zeitraum')).toBeNull()
    expect(within(table).getByRole('cell', { name: /^-14\.520,00\s€$/ })).toBeDefined()
    expect(within(table).getByRole('cell', { name: /^-1\.210,00\s€$/ })).toBeDefined()
    fireEvent.click(within(table).getByRole('button', { name: 'Wohnen aufklappen' }))
    fireEvent.click(within(table).getByRole('button', { name: 'Miete' }))
    expect(navigate).toHaveBeenCalledWith({
      view: 'transactions',
      mode: 'list',
      filter: { from: '2026-09-01', to: '2026-11-30', category: 9 },
    })
    // Its transaction list would not match the shown sum.
    expect(within(table).getByText('teilweise')).toBeDefined()
    expect(within(table).queryByRole('button', { name: 'Freizeit' })).toBeNull()
  })

  it('ändert die Anzahl der Monate schrittweise und per Eingabe', async () => {
    mockApi({
      [`${URL}12`]: () => costs(),
      [`${URL}2`]: () => costs({ months: 2, period: { start: '2026-10-01', end: '2026-11-30' } }),
      [`${URL}1`]: () => costs({ months: 1, period: { start: '2026-11-01', end: '2026-11-30' } }),
    })
    renderWithClient(<RunningCostsReport />)

    const more = await screen.findByRole<HTMLButtonElement>('button', { name: 'Einen Monat mehr' })
    expect(more.disabled).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: 'Einen Monat weniger' }))
    expect(await screen.findByText('01.10.2026 bis 30.11.2026')).toBeDefined()
    fireEvent.change(screen.getByRole('textbox'), { target: { value: '1' } })
    expect(await screen.findByText('01.11.2026 bis 30.11.2026')).toBeDefined()
    expect(
      screen.getByRole<HTMLButtonElement>('button', { name: 'Einen Monat weniger' }).disabled,
    ).toBe(true)
  })

  it('nimmt nur ganze Zahlen im möglichen Bereich an', async () => {
    const { calls } = mockApi({ [`${URL}12`]: () => costs() })
    renderWithClient(<RunningCostsReport />)
    const input = await screen.findByRole<HTMLInputElement>('textbox')

    for (const text of ['2,5', '2.5', '-2', '2a', ' 2', '1e0']) {
      fireEvent.change(input, { target: { value: text } })
      expect(input.value).toBe('3')
    }
    for (const text of ['', '0', '4']) {
      fireEvent.change(input, { target: { value: text } })
      expect(input.value).toBe(text)
      expect(input.getAttribute('aria-invalid')).toBe('true')
    }
    // Leaving the field restores the evaluated number.
    fireEvent.blur(input)
    expect([input.value, input.getAttribute('aria-invalid')]).toEqual(['3', 'false'])
    expect(calls).toHaveLength(1)
  })

  it('überschreibt einen berechneten Wert und setzt ihn zurück', async () => {
    let manual: number | null = null
    const { calls } = mockApi({
      [`${URL}12`]: () =>
        costs({
          monthly_cents: manual ?? -120000,
          rows: [
            row({
              monthly_cents: manual ?? -120000,
              yearly_cents: (manual ?? -120000) * 12,
              manual: manual !== null,
              children: [row({ category_id: 9, name: 'Miete' })],
            }),
          ],
        }),
      'PATCH /api/categories/1': (init) => {
        const body = JSON.parse(init?.body as string) as { running_cost_manual_cents: number | null }
        manual = body.running_cost_manual_cents
        return {}
      },
    })
    const bodies = () => calls.filter((c) => c.key.startsWith('PATCH')).map((c) => c.init?.body)
    renderWithClient(<RunningCostsReport />)

    fireEvent.click(await screen.findByRole('button', { name: 'Monatswert für Wohnen ändern' }))
    const input = screen.getByLabelText<HTMLInputElement>('Monatswert für Wohnen')
    expect(input.value).toBe('-1200,00')
    const save = screen.getByRole<HTMLButtonElement>('button', { name: 'Speichern' })
    fireEvent.change(input, { target: { value: 'viel' } })
    expect(save.disabled).toBe(true)
    fireEvent.change(input, { target: { value: '1.300' } })
    fireEvent.click(save)

    // Both the monthly and the yearly value are manual now.
    expect(await screen.findAllByText('manuell')).toHaveLength(2)
    expect(bodies()).toEqual(['{"running_cost_manual_cents":-130000}'])
    // Heading, row and sum.
    expect(screen.getAllByText(/^-1\.300,00\s€$/)).toHaveLength(3)
    expect(screen.getByText(/^berechnet: -1\.200,00\s€$/)).toBeDefined()
    fireEvent.click(screen.getByRole('button', { name: 'Wohnen aufklappen' }))
    expect(screen.getByRole('button', { name: 'Miete' }).closest('tr')?.title).toMatch(/Zählt nicht/)

    fireEvent.click(screen.getByRole('button', { name: 'Berechneten Jahreswert für Wohnen verwenden' }))
    await waitFor(() => {
      expect(screen.queryByText('manuell')).toBeNull()
    })
    expect(bodies().at(-1)).toBe('{"running_cost_manual_cents":null}')
  })

  it('speichert einen eingegebenen Jahreswert als solchen', async () => {
    const { calls } = mockApi({ [`${URL}12`]: () => costs(), 'PATCH /api/categories/1': () => ({}) })
    renderWithClient(<RunningCostsReport />)

    fireEvent.click(await screen.findByRole('button', { name: 'Jahreswert für Wohnen ändern' }))
    const input = screen.getByLabelText<HTMLInputElement>('Jahreswert für Wohnen')
    expect(input.value).toBe('-14400,00')
    fireEvent.change(input, { target: { value: '1000' } })
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => {
      expect(calls.find((c) => c.key.startsWith('PATCH'))?.init?.body).toBe(
        '{"running_cost_manual_year_cents":-100000}',
      )
    })
  })

  it('führt zur Auswahl der Kategorien, solange keine ausgewählt ist', async () => {
    const navigate = vi.fn()
    mockApi({
      [`${URL}12`]: () =>
        costs({ has_categories: false, rows: [], monthly_cents: 0, yearly_cents: 0 }),
    })
    renderWithClient(<RunningCostsReport />, { navigate })

    fireEvent.click(await screen.findByRole('button', { name: 'Kategorien auswählen' }))
    expect(navigate).toHaveBeenCalledWith({ view: 'rules', tab: 'categories' })
  })

  it('erklärt, wenn es noch keinen vollständigen Monat gibt', async () => {
    mockApi({ [`${URL}12`]: () => costs({ period: null, months: 0, available_months: 0, rows: [] }) })
    renderWithClient(<RunningCostsReport />)
    expect(await screen.findByText(/Noch kein vollständiger Monat/)).toBeDefined()
  })
})
