import { formatCents } from '../../components/format'

const percent = new Intl.NumberFormat('de-DE', {
  style: 'percent',
  maximumFractionDigits: 0,
  signDisplay: 'exceptZero',
})

export interface Change {
  text: string
  /** Direction of the amount (by absolute value); `null` if unchanged or not comparable. */
  trend: 'up' | 'down' | null
}

/**
 * The value of an earlier period with the change in percent behind it, by
 * absolute values: for expenses "+" means more was spent now.
 */
export function describeChange(currentCents: number, previousCents: number): Change {
  const current = Math.abs(currentCents)
  const previous = Math.abs(previousCents)
  const diff = current - previous
  if (current === 0 && previous === 0) {
    return { text: '–', trend: null }
  }
  const value = formatCents(previousCents)
  if (diff === 0) {
    return { text: `${value} (±0 %)`, trend: null }
  }
  const trend = diff > 0 ? 'up' : 'down'
  if (previous === 0) {
    return { text: `${value} (neu)`, trend }
  }
  return { text: `${value} (${percent.format(diff / previous)})`, trend }
}

export function formatShare(share: number): string {
  return new Intl.NumberFormat('de-DE', { style: 'percent', maximumFractionDigits: 1 }).format(
    share,
  )
}
