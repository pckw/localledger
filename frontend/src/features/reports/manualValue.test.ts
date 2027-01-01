import { describe, expect, it } from 'vitest'
import { manualValueInput, parseManualValue } from './manualValue'

describe('parseManualValue', () => {
  it('nimmt ohne Vorzeichen die Richtung der Kategorie', () => {
    expect(parseManualValue('1.300', 'expense')).toBe(-130000)
    expect(parseManualValue('50,5 €', 'transfer')).toBe(-5050)
    expect(parseManualValue('50', 'income')).toBe(5000)
  })

  it('beachtet ein angegebenes Vorzeichen', () => {
    expect(parseManualValue(' -12,34', 'income')).toBe(-1234)
    expect(parseManualValue('+12,34', 'expense')).toBe(1234)
  })

  it('unterscheidet null Euro und ungültige Eingaben', () => {
    expect(Object.is(parseManualValue('0', 'expense'), 0)).toBe(true)
    for (const text of ['', '-', 'abc', '12.5', '1,234']) {
      expect(parseManualValue(text, 'expense')).toBeNull()
    }
  })

  it('liest den vorausgefüllten Wert unverändert zurück', () => {
    for (const kind of ['expense', 'income', 'transfer'] as const) {
      for (const cents of [-123456, 0, 789]) {
        expect(parseManualValue(manualValueInput(cents, kind), kind)).toBe(cents)
      }
    }
  })
})
