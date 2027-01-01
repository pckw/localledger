import type { Schemas } from '../../api/types'
import { centsToEuroInput, parseEuroToCents } from '../rules/conditions'

export type Split = Schemas['SplitOut']
export type SplitPart = Schemas['SplitPartIn']

/** One row of the split editor; the amount is kept as typed. */
export interface PartDraft {
  /** Stable React key. */
  key: number
  /** The existing part, `null` for a new one. */
  id: number | null
  amount: string
  categoryId: number | null
  note: string
}

/**
 * A typed amount as signed cents. Without a sign it goes in the direction of the
 * whole transaction: "20" of an expense is an expense. `null` if invalid.
 */
export function parsePartAmount(text: string, totalCents: number): number | null {
  const cents = parseEuroToCents(text)
  if (cents === null || cents === 0) {
    return cents
  }
  const sign = text.trim().charAt(0)
  const positive = sign === '+' || (sign !== '-' && totalCents > 0)
  return positive ? cents : -cents
}

/** Input text that `parsePartAmount` turns back into the same value. */
export function partAmountInput(cents: number, totalCents: number): string {
  const sameDirection = cents === 0 || cents > 0 === totalCents > 0
  return (sameDirection ? '' : cents > 0 ? '+' : '-') + centsToEuroInput(cents)
}

/** What is still to be distributed; empty amounts count as 0, `null` if one is invalid. */
export function remainingCents(parts: readonly PartDraft[], totalCents: number): number | null {
  let rest = totalCents
  for (const part of parts) {
    if (part.amount.trim() === '') {
      continue
    }
    const cents = parsePartAmount(part.amount, totalCents)
    if (cents === null) {
      return null
    }
    rest -= cents
  }
  return rest
}

export function emptyPart(key: number): PartDraft {
  return { key, id: null, amount: '', categoryId: null, note: '' }
}

/** The existing parts, or two new ones of which the first takes over category and note. */
export function initialParts({ original, parts }: Split): PartDraft[] {
  if (parts.length > 0) {
    return parts.map((part, index) => ({
      key: index,
      id: part.id,
      amount: partAmountInput(part.amount_cents, original.amount_cents),
      categoryId: part.category_id,
      note: part.note ?? '',
    }))
  }
  return [
    { ...emptyPart(0), categoryId: original.category_id, note: original.note ?? '' },
    emptyPart(1),
  ]
}

/** The request body, or `null` while the parts do not add up to the total. */
export function readyParts(drafts: readonly PartDraft[], totalCents: number): SplitPart[] | null {
  if (drafts.length < 2 || remainingCents(drafts, totalCents) !== 0) {
    return null
  }
  const parts: SplitPart[] = []
  for (const draft of drafts) {
    const cents = parsePartAmount(draft.amount, totalCents)
    if (cents === null || cents === 0) {
      return null
    }
    parts.push({
      id: draft.id,
      amount_cents: cents,
      category_id: draft.categoryId,
      note: draft.note.trim() || null,
    })
  }
  return parts
}
