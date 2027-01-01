import type { Schemas } from '../../api/types'

export type Condition = Schemas['ConditionModel']
export type RuleField = Schemas['RuleField']
export type RuleOperator = Schemas['RuleOperator']

export const FIELD_LABELS: Record<RuleField, string> = {
  counterparty: 'Gegenpartei',
  purpose: 'Verwendungszweck',
  booking_text: 'Buchungstext',
  counterparty_iban: 'IBAN',
  amount: 'Betrag',
  direction: 'Richtung',
}

export const FIELDS = Object.keys(FIELD_LABELS) as RuleField[]

export const OPERATOR_LABELS: Record<RuleOperator, string> = {
  contains: 'enthält',
  equals: 'ist gleich',
  starts_with: 'beginnt mit',
  regex: 'passt zu (regulärer Ausdruck)',
  between: 'liegt zwischen',
  is: 'ist',
}

const TEXT_OPERATORS: RuleOperator[] = ['contains', 'equals', 'starts_with', 'regex']

/** Operators the backend accepts per field (see `domain/rules.py`). */
export function operatorsFor(field: RuleField): RuleOperator[] {
  switch (field) {
    case 'amount':
      return ['equals', 'between']
    case 'direction':
      return ['is']
    default:
      return TEXT_OPERATORS
  }
}

export function defaultCondition(field: RuleField): Condition {
  switch (field) {
    case 'amount':
      return { field, operator: 'equals', value: '' }
    case 'direction':
      return { field, operator: 'is', value: 'expense' }
    default:
      return { field, operator: 'contains', value: '' }
  }
}

/**
 * Euro amount as typed by a person ("1.234,5", "12", "12,50") to cents, without
 * floating point. Returns `null` for anything else. The sign is ignored: rules
 * compare amounts without sign, the direction is a separate condition.
 */
export function parseEuroToCents(text: string): number | null {
  const cleaned = text.trim().replace(/^[-+]/, '').replace(/\s|€/g, '')
  const match = /^(\d{1,3}(?:\.\d{3})*|\d+)(?:,(\d{1,2}))?$/.exec(cleaned)
  if (match === null) {
    return null
  }
  const euros = Number(match[1].replace(/\./g, ''))
  // `at` is typed as possibly undefined: the cents group is optional.
  const cents = Number((match.at(2) ?? '').padEnd(2, '0'))
  return euros * 100 + cents
}

/** Cents to the input format "1234,50". */
export function centsToEuroInput(cents: number): string {
  const abs = Math.abs(cents)
  return `${String(Math.floor(abs / 100))},${String(abs % 100).padStart(2, '0')}`
}

const euro = new Intl.NumberFormat('de-DE', { style: 'currency', currency: 'EUR' })

function centsText(value: string): string {
  const cents = Number(value)
  return Number.isInteger(cents) ? euro.format(cents / 100) : value
}

/** Human readable condition, e.g. `Gegenpartei ist gleich „REWE“`. */
export function describeCondition(condition: Condition): string {
  const field = FIELD_LABELS[condition.field]
  if (condition.field === 'direction') {
    return `${field}: ${condition.value === 'income' ? 'Einnahme' : 'Ausgabe'}`
  }
  if (condition.field === 'amount') {
    if (condition.operator === 'between') {
      const [min = '', max = ''] = condition.value.split(':')
      return `${field} zwischen ${centsText(min)} und ${centsText(max)}`
    }
    return `${field} ${OPERATOR_LABELS[condition.operator]} ${centsText(condition.value)}`
  }
  return `${field} ${OPERATOR_LABELS[condition.operator]} „${condition.value}“`
}

/** True if the condition has everything the backend needs. */
export function isConditionComplete(condition: Condition): boolean {
  if (condition.field === 'amount') {
    const parts = condition.operator === 'between' ? condition.value.split(':') : [condition.value]
    return (
      parts.length === (condition.operator === 'between' ? 2 : 1) &&
      parts.every((part) => /^\d+$/.test(part))
    )
  }
  return condition.value.trim() !== ''
}
