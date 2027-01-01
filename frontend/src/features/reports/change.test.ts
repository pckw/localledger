import { describe, expect, it } from 'vitest'
import { describeChange, formatShare } from './change'

const normalize = (text: string) => text.replace(/\s/g, ' ')

describe('describeChange', () => {
  it('zeigt den Vergleichswert und die Änderung in Prozent nach Betrag ohne Vorzeichen', () => {
    const more = describeChange(-12000, -10000)
    expect(normalize(more.text)).toBe('-100,00 € (+20 %)')
    expect(more.trend).toBe('up')
    const less = describeChange(5000, 10000)
    expect(normalize(less.text)).toBe('100,00 € (-50 %)')
    expect(less.trend).toBe('down')
  })

  it('kennzeichnet neue und unveränderte Beträge', () => {
    expect(normalize(describeChange(-500, 0).text)).toBe('0,00 € (neu)')
    expect(describeChange(0, 0)).toEqual({ text: '–', trend: null })
    expect(normalize(describeChange(-500, -500).text)).toBe('-5,00 € (±0 %)')
    expect(describeChange(-500, -500).trend).toBeNull()
  })

  it('formatiert Anteile', () => {
    expect(normalize(formatShare(0.1234))).toBe('12,3 %')
  })
})
