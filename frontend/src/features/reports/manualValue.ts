import type { CategoryKind } from '../categories/api'
import { centsToEuroInput, parseEuroToCents } from '../rules/conditions'

/**
 * A typed monthly value as signed cents. Without a sign the kind of the category
 * decides: "50" are costs, for an income category it is income. `null` if invalid.
 */
export function parseManualValue(text: string, kind: CategoryKind): number | null {
  const cents = parseEuroToCents(text)
  if (cents === null || cents === 0) {
    return cents
  }
  const sign = text.trim().charAt(0)
  const positive = sign === '+' || (sign !== '-' && kind === 'income')
  return positive ? cents : -cents
}

/** Input text that `parseManualValue` turns back into the same value. */
export function manualValueInput(cents: number, kind: CategoryKind): string {
  const sign = cents < 0 ? '-' : cents > 0 && kind !== 'income' ? '+' : ''
  return sign + centsToEuroInput(cents)
}
