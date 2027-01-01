import { describe, expect, it } from 'vitest'
import { emptyPart, parsePartAmount, partAmountInput, readyParts, remainingCents } from './split'

function part(key: number, amount: string) {
  return { ...emptyPart(key), amount }
}

describe('Aufteilung', () => {
  it('liest Beträge in Richtung der Buchung, ein Vorzeichen geht vor', () => {
    expect(parsePartAmount('20', -5000)).toBe(-2000)
    expect(parsePartAmount('+2,5', -5000)).toBe(250)
    expect(parsePartAmount('20', 5000)).toBe(2000)
    expect(parsePartAmount('-20', 5000)).toBe(-2000)
    expect(parsePartAmount('abc', -5000)).toBeNull()
  })

  it('schreibt Beträge so, dass sie wieder gleich gelesen werden', () => {
    for (const total of [-5000, 5000]) {
      for (const cents of [-1234, -5, 5, 1234]) {
        expect(parsePartAmount(partAmountInput(cents, total), total)).toBe(cents)
      }
    }
  })

  it('berechnet den Rest und gibt nur vollständige Aufteilungen frei', () => {
    expect(remainingCents([part(0, '20'), part(1, '')], -5000)).toBe(-3000)
    expect(remainingCents([part(0, '20'), part(1, 'x')], -5000)).toBeNull()
    expect(readyParts([part(0, '20'), part(1, '29,99')], -5000)).toBeNull()
    expect(readyParts([part(0, '50'), part(1, '')], -5000)).toBeNull()
    expect(readyParts([part(0, '50'), part(1, '0')], -5000)).toBeNull()
    expect(readyParts([part(0, '50')], -5000)).toBeNull()
    expect(readyParts([part(0, '55'), part(1, '+5')], -5000)?.map((p) => p.amount_cents)).toEqual([
      -5500, 500,
    ])
  })
})
