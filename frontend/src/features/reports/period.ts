import { formatDate, formatMonth } from '../../components/format'

export type PeriodKind = 'month' | 'quarter' | 'year' | 'custom'

/** A report period; `from` and `to` are inclusive ISO dates. */
export interface ReportPeriod {
  kind: PeriodKind
  from: string
  to: string
}

function iso(year: number, month: number, day: number): string {
  // Date.UTC normalizes overflow (month 13, day 0) without time zone effects.
  const date = new Date(Date.UTC(year, month - 1, day))
  return date.toISOString().slice(0, 10)
}

function parts(isoDate: string): [number, number, number] {
  const [year, month, day] = isoDate.split('-').map(Number)
  return [year, month, day]
}

/** The month, quarter or year containing `isoDate`. */
export function periodContaining(kind: Exclude<PeriodKind, 'custom'>, isoDate: string): ReportPeriod {
  const [year, month] = parts(isoDate)
  switch (kind) {
    case 'month':
      return { kind, from: iso(year, month, 1), to: iso(year, month + 1, 0) }
    case 'quarter': {
      const first = Math.floor((month - 1) / 3) * 3 + 1
      return { kind, from: iso(year, first, 1), to: iso(year, first + 3, 0) }
    }
    case 'year':
      return { kind, from: iso(year, 1, 1), to: iso(year, 12, 31) }
  }
}

/** January 1st of the year of `isoDate`. */
export function yearStart(isoDate: string): string {
  return `${isoDate.slice(0, 4)}-01-01`
}

/** From the start of the year in which the period ends up to its end. */
export function yearToDate(period: ReportPeriod): { from: string; to: string } {
  return { from: yearStart(period.to), to: period.to }
}

/** Next (`+1`) or previous (`-1`) period of the same kind; custom periods move by their length. */
export function shiftPeriod(period: ReportPeriod, step: 1 | -1): ReportPeriod {
  const [year, month, day] = parts(period.from)
  switch (period.kind) {
    case 'month':
      return periodContaining('month', iso(year, month + step, 1))
    case 'quarter':
      return periodContaining('quarter', iso(year, month + 3 * step, 1))
    case 'year':
      return periodContaining('year', iso(year + step, 1, 1))
    case 'custom': {
      const days =
        (Date.parse(`${period.to}T00:00:00Z`) - Date.parse(`${period.from}T00:00:00Z`)) /
          86_400_000 +
        1
      const [toYear, toMonth, toDay] = parts(period.to)
      return {
        kind: 'custom',
        from: iso(year, month, day + step * days),
        to: iso(toYear, toMonth, toDay + step * days),
      }
    }
  }
}

/**
 * Months shown in the timeline: the twelve months up to the end of the period,
 * or the whole period if it is longer.
 */
export function timelineRange(period: ReportPeriod): { from: string; to: string } {
  const [toYear, toMonth] = parts(period.to)
  const [fromYear, fromMonth] = parts(period.from)
  const yearBack = iso(toYear, toMonth - 11, 1)
  const periodStart = iso(fromYear, fromMonth, 1)
  return {
    from: periodStart < yearBack ? periodStart : yearBack,
    to: iso(toYear, toMonth + 1, 0),
  }
}

/**
 * Keeps the shown months while the period stays inside them, so that selecting a
 * month in the timeline does not move it. A window stretched by a long period
 * shrinks again.
 */
export function followPeriod(
  shown: { from: string; to: string },
  period: ReportPeriod,
): { from: string; to: string } {
  const next = timelineRange(period)
  const contained = period.from >= shown.from && period.to <= shown.to
  const [fromYear, fromMonth] = parts(shown.from)
  const twelveMonths = iso(fromYear, fromMonth + 12, 0) === shown.to
  return contained && twelveMonths ? shown : next
}

export function periodLabel(period: ReportPeriod): string {
  const [year, month] = parts(period.from)
  switch (period.kind) {
    case 'month':
      return formatMonth(year, month)
    case 'quarter':
      return `${String(Math.floor((month - 1) / 3) + 1)}. Quartal ${String(year)}`
    case 'year':
      return String(year)
    case 'custom':
      return `${formatDate(period.from)} bis ${formatDate(period.to)}`
  }
}

/** Short label for comparison periods, e.g. "Nov. 2026" or "01.11.–30.11.2026". */
export function rangeLabel(from: string, to: string): string {
  return from === to ? formatDate(from) : `${formatDate(from)} bis ${formatDate(to)}`
}
