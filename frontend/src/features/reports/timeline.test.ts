import { describe, expect, it } from 'vitest'
import type { Category } from '../categories/api'
import type { MonthRow } from './api'
import { axisAmount, cumulate, timelineSeries } from './timeline'

const colors = {
  text: '#000',
  muted: '#111',
  border: '#222',
  surface: '#fff',
  income: '#0f0',
  expense: '#f00',
  accent: '#00f',
}

function row(month: number, expenses: [number | null, number][]): MonthRow {
  const total = expenses.reduce((sum, [, cents]) => sum + cents, 0)
  return {
    year: 2026,
    month,
    income_cents: 100000,
    expense_cents: total,
    transfer_cents: -500,
    balance_cents: 100000 + total,
    expenses_by_main_category: expenses.map(([category_id, total_cents]) => ({
      category_id,
      total_cents,
    })),
    income_by_main_category: [],
    expenses_by_category: [],
    income_by_category: [],
  }
}

const rows = [
  row(11, [[null, -1000]]),
  row(12, [
    [1, -5000],
    [null, -200],
  ]),
]

describe('timelineSeries', () => {
  it('zeigt Ausgaben positiv und den Saldo als Linie', () => {
    const series = timelineSeries('totals', rows, [], colors, false)
    expect(series.map((s) => [s.name, s.type, s.values])).toEqual([
      ['Einnahmen', 'bar', [100000, 100000]],
      ['Ausgaben', 'bar', [1000, 5200]],
      ['Saldo', 'line', [99000, 94800]],
    ])
    expect(timelineSeries('totals', rows, [], colors, true).map((s) => s.name)).toContain(
      'Umbuchungen',
    )
  })

  it('stapelt Ausgaben je Hauptkategorie, größte zuerst, mit Nullwerten', () => {
    const categories = [{ id: 1, name: 'Wohnen', color: '#abc' }] as Category[]
    const series = timelineSeries('expenses', rows, categories, colors, false)
    expect(series.map((s) => [s.name, s.values])).toEqual([
      ['Wohnen', [0, 5000]],
      ['Unkategorisiert', [1000, 200]],
    ])
    expect(series[0].color).toBe('#abc')
  })
})

describe('Unterkategorien', () => {
  const categories = [
    { id: 1, name: 'Wohnen', color: '#abc', parent_id: null },
    { id: 2, name: 'Miete', color: '#abc', parent_id: 1 },
    { id: 3, name: 'Strom', color: '#def', parent_id: 1 },
    { id: 4, name: 'Auto', color: null, parent_id: null },
  ] as Category[]
  const withParts = rows.map((r) => ({
    ...r,
    expenses_by_category: [
      { category_id: 1, total_cents: -100 },
      { category_id: 2, total_cents: -4000 },
      { category_id: 3, total_cents: -900 },
      { category_id: 4, total_cents: -9999 },
      { category_id: null, total_cents: -200 },
    ],
  }))

  it('teilt eine Hauptkategorie samt direkt gebuchter Umsätze auf', () => {
    const series = timelineSeries('expenses', withParts, categories, colors, false, {
      mainCategory: 1,
    })
    expect(series.map((s) => [s.name, s.values])).toEqual([
      ['Miete', [4000, 4000]],
      ['Strom', [900, 900]],
      ['Wohnen (ohne Unterkategorie)', [100, 100]],
    ])
    // An inherited color would not tell the parts apart.
    expect(new Set(series.map((s) => s.color)).size).toBe(3)
    expect(series[1].color).toBe('#def')
  })

  it('summiert Unterkategorien kumuliert', () => {
    const [rent] = timelineSeries('expenses', withParts, categories, colors, false, {
      mainCategory: 1,
      cumulative: true,
    })
    expect(rent.values).toEqual([4000, 8000])
  })
})

describe('kumulierte Reihen', () => {
  const year = (value: number, month: MonthRow): MonthRow => ({ ...month, year: value })
  const acrossYears = [
    year(2025, row(11, [[2, -300]])),
    year(2025, row(12, [[1, -5000]])),
    year(2026, row(1, [[1, -700]])),
    year(2026, row(2, [[null, -200]])),
  ]

  it('summiert je Kalenderjahr und beginnt im Januar neu', () => {
    expect(cumulate([1, 2, 3, 4], acrossYears)).toEqual([1, 3, 3, 7])
  })

  it('rechnet ausgeblendete Monate seit Januar ein, zeigt sie aber nicht', () => {
    const categories = [
      { id: 1, name: 'Wohnen', color: null },
      { id: 2, name: 'Auto', color: null },
    ] as Category[]
    const options = { cumulative: true, firstShown: 1 }
    const series = timelineSeries('expenses', acrossYears, categories, colors, false, options)
    expect(series.map((s) => [s.name, s.values])).toEqual([
      ['Wohnen', [5000, 700, 700]],
      ['Unkategorisiert', [0, 0, 200]],
      ['Auto', [300, 0, 0]],
    ])
    // The view per month leaves out what only occurs in hidden months, with the same colors.
    const monthly = timelineSeries('expenses', acrossYears, categories, colors, false, {
      firstShown: 1,
    })
    expect(monthly.map((s) => [s.name, s.values, s.color])).toEqual([
      ['Wohnen', [5000, 700, 0], series[0].color],
      ['Unkategorisiert', [0, 0, 200], series[1].color],
    ])
    const totals = timelineSeries('totals', acrossYears, [], colors, false, options)
    expect(totals[0].values).toEqual([200000, 100000, 200000])
  })

  it('summiert Einnahmen je Kategorie', () => {
    const income = acrossYears.map((r) => ({
      ...r,
      income_by_main_category: [{ category_id: null, total_cents: 1000 }],
    }))
    const series = timelineSeries('income', income, [], colors, false, { cumulative: true })
    expect(series.map((s) => s.values)).toEqual([[1000, 2000, 1000, 2000]])
  })
})

it('beschriftet die Achse in ganzen Euro und nur bei feinen Schritten mit Cent', () => {
  expect(axisAmount(150000)).toBe('1.500 €')
  expect(axisAmount(-250).replace(/\s/g, ' ')).toBe('-2,50 €')
})
