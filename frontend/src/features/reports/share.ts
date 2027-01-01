const percent = new Intl.NumberFormat('de-DE', { style: 'percent', maximumFractionDigits: 1 })

export function formatShare(share: number): string {
  return percent.format(share)
}
