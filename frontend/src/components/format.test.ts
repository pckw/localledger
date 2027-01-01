import { describe, expect, it } from 'vitest'
import { formatCents, formatDate, formatDateTime, formatMonth, plural } from './format'

describe('format', () => {
  it('formatiert Cent als Euro', () => {
    expect(formatCents(-123456).replace(/\s/g, ' ')).toBe('-1.234,56 €')
    expect(formatCents(5).replace(/\s/g, ' ')).toBe('0,05 €')
  })

  it('formatiert ISO-Daten deutsch', () => {
    expect(formatDate('2026-01-05')).toBe('05.01.2026')
    expect(formatMonth(2026, 3)).toBe('März 2026')
  })

  it('liest UTC-Zeitstempel ohne Offset als UTC', () => {
    const local = formatDateTime('2026-12-19T10:00:00')
    const utc = formatDateTime('2026-12-19T10:00:00', { utc: true })
    const offsetMinutes = new Date('2026-12-19T10:00:00').getTimezoneOffset()
    expect(utc === local).toBe(offsetMinutes === 0)
  })

  it('wählt Singular oder Plural', () => {
    expect(plural(1, 'Datei', 'Dateien')).toBe('1 Datei')
    expect(plural(1200, 'Datei', 'Dateien')).toBe('1.200 Dateien')
  })
})
