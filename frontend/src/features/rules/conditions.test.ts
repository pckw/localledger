import { describe, expect, it } from 'vitest'
import {
  centsToEuroInput,
  describeCondition,
  isConditionComplete,
  parseEuroToCents,
} from './conditions'

describe('conditions', () => {
  it('liest Euro-Beträge ohne Fließkomma', () => {
    expect(parseEuroToCents('12,5')).toBe(1250)
    expect(parseEuroToCents('1.234,56 €')).toBe(123456)
    expect(parseEuroToCents('-0,07')).toBe(7)
    expect(parseEuroToCents('19')).toBe(1900)
    expect(parseEuroToCents('12.5')).toBeNull()
    expect(parseEuroToCents('abc')).toBeNull()
    expect(centsToEuroInput(123456)).toBe('1234,56')
  })

  it('beschreibt Bedingungen', () => {
    expect(describeCondition({ field: 'counterparty', operator: 'equals', value: 'REWE' })).toBe(
      'Gegenpartei ist gleich „REWE“',
    )
    expect(describeCondition({ field: 'direction', operator: 'is', value: 'income' })).toBe(
      'Richtung: Einnahme',
    )
    expect(
      describeCondition({ field: 'amount', operator: 'between', value: '1000:2500' }).replace(
        /\s/g,
        ' ',
      ),
    ).toBe('Betrag zwischen 10,00 € und 25,00 €')
  })

  it('prüft Vollständigkeit', () => {
    expect(isConditionComplete({ field: 'amount', operator: 'between', value: '100:' })).toBe(
      false,
    )
    expect(isConditionComplete({ field: 'amount', operator: 'equals', value: '100' })).toBe(true)
    expect(isConditionComplete({ field: 'purpose', operator: 'contains', value: ' ' })).toBe(false)
  })
})
