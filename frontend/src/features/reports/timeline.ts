import type { EChartsCoreOption } from 'echarts/core'
import { formatCents, formatMonth } from '../../components/format'
import type { Category } from '../categories/api'
import type { MonthRow } from './api'
import type { ReportPeriod } from './period'

export type TimelineMode = 'totals' | 'expenses' | 'income'

export interface TimelineColors {
  text: string
  muted: string
  border: string
  surface: string
  income: string
  expense: string
  accent: string
}

export interface TimelineSeries {
  name: string
  type: 'bar' | 'line'
  color: string
  /** Set for categories; null = uncategorized. */
  categoryId?: number | null
  /** Set for stacked bars. */
  stack?: string
  /** One value in cents per month. */
  values: number[]
}

/** Used for categories without a color of their own. */
const PALETTE = [
  '#5b8def',
  '#e8964a',
  '#4fb0a5',
  '#b07cd8',
  '#d6b23f',
  '#e0719b',
  '#7aa84f',
  '#8c8f99',
]
const UNCATEGORIZED_COLOR = '#9aa1ac'

export function monthKey(year: number, month: number): string {
  return `${String(year)}-${String(month).padStart(2, '0')}`
}

/** Whether a month lies (partly) inside the selected report period. */
export function isSelected(row: MonthRow, period: ReportPeriod): boolean {
  const key = monthKey(row.year, row.month)
  return key >= period.from.slice(0, 7) && key <= period.to.slice(0, 7)
}

/** Whether a month belongs to the shown months, which start at the ISO date `from`. */
export function isShown(row: MonthRow, from: string): boolean {
  return monthKey(row.year, row.month) >= from.slice(0, 7)
}

/** Income, expenses (as positive values) and balance per month. */
function totalsSeries(
  rows: MonthRow[],
  colors: TimelineColors,
  includeTransfers: boolean,
): TimelineSeries[] {
  const income = rows.map((r) => r.income_cents)
  const expenses = rows.map((r) => -r.expense_cents)
  const series: TimelineSeries[] = [
    { name: 'Einnahmen', type: 'bar', color: colors.income, values: income },
    { name: 'Ausgaben', type: 'bar', color: colors.expense, values: expenses },
  ]
  if (includeTransfers) {
    series.push({
      name: 'Umbuchungen',
      type: 'bar',
      color: colors.muted,
      values: rows.map((r) => r.transfer_cents),
    })
  }
  series.push({
    name: 'Saldo',
    type: 'line',
    color: colors.accent,
    values: rows.map((r) => r.balance_cents),
  })
  return series
}

type AmountsKey = `${'expenses' | 'income'}_by_${'main_category' | 'category'}`

/** Values per month for each category in `key`, optionally only for some categories. */
function valuesByCategory(
  rows: MonthRow[],
  key: AmountsKey,
  sign: 1 | -1,
  include: (id: number | null) => boolean = () => true,
): Map<number | null, number[]> {
  const perCategory = new Map<number | null, number[]>()
  rows.forEach((row, index) => {
    for (const item of row[key]) {
      if (!include(item.category_id)) {
        continue
      }
      let values = perCategory.get(item.category_id)
      if (values === undefined) {
        values = rows.map(() => 0)
        perCategory.set(item.category_id, values)
      }
      values[index] = sign * item.total_cents
    }
  })
  return perCategory
}

/**
 * Expenses (as positive values) or income per month, stacked by main category,
 * or by the subcategories of `mainCategory` if it is given.
 * Largest first within the shown months; categories that only occur in the
 * hidden months before `firstShown` come last, so colors do not depend on them.
 */
function categorySeries(
  section: 'expenses' | 'income',
  rows: MonthRow[],
  categories: Category[],
  firstShown: number,
  mainCategory: number | undefined,
): TimelineSeries[] {
  const byId = new Map(categories.map((c) => [c.id, c]))
  const sign = section === 'expenses' ? -1 : 1
  const perCategory =
    mainCategory === undefined
      ? valuesByCategory(rows, `${section}_by_main_category`, sign)
      : valuesByCategory(
          rows,
          `${section}_by_category`,
          sign,
          (id) =>
            id !== null && (id === mainCategory || byId.get(id)?.parent_id === mainCategory),
        )
  // Subcategories usually have the color of their main category and would look the same.
  const mainColor = mainCategory === undefined ? undefined : byId.get(mainCategory)?.color
  const nameOf = (id: number | null) => {
    if (id === null) {
      return 'Unkategorisiert'
    }
    const name = byId.get(id)?.name ?? 'Unbekannt'
    return id === mainCategory ? `${name} (ohne Unterkategorie)` : name
  }
  const colorOf = (id: number | null, index: number) => {
    const color = id === null ? UNCATEGORIZED_COLOR : byId.get(id)?.color
    return color && (color !== mainColor || id === mainCategory)
      ? color
      : PALETTE[index % PALETTE.length]
  }
  const sum = (values: number[]) => values.slice(firstShown).reduce((a, b) => a + b, 0)
  const isShown = (values: number[]) => values.slice(firstShown).some((value) => value !== 0)
  return [...perCategory.entries()]
    .sort(([, a], [, b]) => Number(isShown(b)) - Number(isShown(a)) || sum(b) - sum(a))
    .map(([id, values], index) => ({
      name: nameOf(id),
      categoryId: id,
      type: 'bar',
      stack: section,
      color: colorOf(id, index),
      values,
    }))
}

/** Running totals that start again every January. */
export function cumulate(values: number[], rows: MonthRow[]): number[] {
  let total = 0
  return values.map((value, index) => {
    total = index > 0 && rows[index].year === rows[index - 1].year ? total + value : value
    return total
  })
}

/**
 * Series for the months from index `firstShown` on. The rows before are only
 * needed for running totals; they must reach back to January. `mainCategory`
 * splits one main category into its subcategories.
 */
export function timelineSeries(
  mode: TimelineMode,
  rows: MonthRow[],
  categories: Category[],
  colors: TimelineColors,
  includeTransfers: boolean,
  {
    cumulative = false,
    firstShown = 0,
    mainCategory,
  }: { cumulative?: boolean; firstShown?: number; mainCategory?: number } = {},
): TimelineSeries[] {
  const series =
    mode === 'totals'
      ? totalsSeries(rows, colors, includeTransfers)
      : categorySeries(mode, rows, categories, firstShown, mainCategory)
  return series
    .map((item) => ({
      ...item,
      values: (cumulative ? cumulate(item.values, rows) : item.values).slice(firstShown),
    }))
    .filter((item) => mode === 'totals' || item.values.some((value) => value !== 0))
}

const axisNumber = new Intl.NumberFormat('de-DE', { maximumFractionDigits: 0 })
/** Whole euros; cents only for the fine steps of a zoomed axis. */
export function axisAmount(cents: number): string {
  const rounded = Math.round(cents)
  return rounded % 100 === 0 ? `${axisNumber.format(rounded / 100)} €` : formatCents(rounded)
}

const shortMonth = new Intl.DateTimeFormat('de-DE', { month: 'short' })

function axisLabel(row: MonthRow): string {
  const name = shortMonth.format(new Date(row.year, row.month - 1, 1))
  return `${name}\n${String(row.year)}`
}

export function timelineOption(
  series: TimelineSeries[],
  rows: MonthRow[],
  period: ReportPeriod,
  colors: TimelineColors,
  showLegend = true,
): EChartsCoreOption {
  const selected = rows.map((row) => isSelected(row, period))
  return {
    animation: false,
    // A real font list: ECharts measures the text itself and cannot use 'inherit'.
    textStyle: { fontFamily: "system-ui, 'Segoe UI', Roboto, sans-serif" },
    grid: { left: 8, right: 8, top: showLegend ? 40 : 16, bottom: 8, containLabel: true },
    ...(showLegend && {
      legend: { top: 0, type: 'scroll', textStyle: { color: colors.text } },
    }),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: colors.surface,
      borderColor: colors.border,
      textStyle: { color: colors.text },
      valueFormatter: (value: unknown) =>
        typeof value === 'number' ? formatCents(value) : '–',
    },
    xAxis: {
      type: 'category',
      data: rows.map(axisLabel),
      axisLabel: { color: colors.muted },
      axisLine: { lineStyle: { color: colors.border } },
    },
    yAxis: {
      type: 'value',
      axisLabel: {
        color: colors.muted,
        formatter: axisAmount,
      },
      splitLine: { lineStyle: { color: colors.border } },
    },
    series: series.map((item) => ({
      name: item.name,
      type: item.type,
      stack: item.stack,
      itemStyle: { color: item.color },
      // Months outside the selected period are dimmed.
      data:
        item.type === 'bar'
          ? item.values.map((value, index) => ({
              value,
              itemStyle: { opacity: selected[index] ? 1 : 0.45 },
            }))
          : item.values,
    })),
  }
}

export function monthName(row: MonthRow): string {
  return formatMonth(row.year, row.month)
}
