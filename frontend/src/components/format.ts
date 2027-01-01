const euro = new Intl.NumberFormat('de-DE', { style: 'currency', currency: 'EUR' })
const integer = new Intl.NumberFormat('de-DE')
const date = new Intl.DateTimeFormat('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' })
const monthYear = new Intl.DateTimeFormat('de-DE', { month: 'long', year: 'numeric' })
const dateTime = new Intl.DateTimeFormat('de-DE', { dateStyle: 'medium', timeStyle: 'short' })

/** Amounts arrive as integer cents (ADR 0005); only the display divides. */
export function formatCents(cents: number): string {
  return euro.format(cents / 100)
}

export function formatCount(value: number): string {
  return integer.format(value)
}

/** ISO date (`2026-12-19`) as German date, without time zone shifts. */
export function formatDate(iso: string): string {
  const [year, month, day] = iso.split('-').map(Number)
  return date.format(new Date(year, month - 1, day))
}

export function formatMonth(year: number, month: number): string {
  return monthYear.format(new Date(year, month - 1, 1))
}

/**
 * ISO timestamp without offset. `utc` marks values the backend stores in UTC
 * (e.g. import time); others (e.g. the bank's export time) are local already.
 */
export function formatDateTime(iso: string, { utc = false }: { utc?: boolean } = {}): string {
  const hasOffset = /(?:Z|[+-]\d{2}:\d{2})$/.test(iso)
  return dateTime.format(new Date(utc && !hasOffset ? `${iso}Z` : iso))
}

/** German plural helper: `plural(1, 'Datei', 'Dateien')`. */
export function plural(count: number, one: string, many: string): string {
  return `${formatCount(count)} ${count === 1 ? one : many}`
}
