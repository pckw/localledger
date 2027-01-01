import { describe, expect, it } from 'vitest'
import { followPeriod, periodContaining, periodLabel, shiftPeriod, timelineRange } from './period'

describe('period', () => {
  it('berechnet Monat, Quartal und Jahr', () => {
    expect(periodContaining('month', '2024-02-17')).toEqual({
      kind: 'month',
      from: '2024-02-01',
      to: '2024-02-29',
    })
    expect(periodContaining('quarter', '2026-11-05')).toMatchObject({
      from: '2026-10-01',
      to: '2026-12-31',
    })
    expect(periodContaining('year', '2026-11-05')).toMatchObject({
      from: '2026-01-01',
      to: '2026-12-31',
    })
  })

  it('blättert über Jahresgrenzen', () => {
    const december = periodContaining('month', '2026-12-19')
    expect(shiftPeriod(december, 1)).toMatchObject({ from: '2027-01-01', to: '2027-01-31' })
    const q1 = periodContaining('quarter', '2026-02-01')
    expect(shiftPeriod(q1, -1)).toMatchObject({ from: '2025-10-01', to: '2025-12-31' })
  })

  it('verschiebt freie Zeiträume um ihre Länge', () => {
    expect(shiftPeriod({ kind: 'custom', from: '2026-03-01', to: '2026-03-10' }, 1)).toEqual({
      kind: 'custom',
      from: '2026-03-11',
      to: '2026-03-20',
    })
  })

  it('beschriftet Zeiträume deutsch', () => {
    expect(periodLabel(periodContaining('month', '2026-03-03'))).toBe('März 2026')
    expect(periodLabel(periodContaining('quarter', '2026-11-03'))).toBe('4. Quartal 2026')
    expect(periodLabel({ kind: 'custom', from: '2026-01-01', to: '2026-01-15' })).toBe(
      '01.01.2026 bis 15.01.2026',
    )
  })
})

describe('timelineRange', () => {
  it('reicht zwölf Monate bis zum Ende des Zeitraums', () => {
    expect(timelineRange(periodContaining('month', '2026-02-10'))).toEqual({
      from: '2025-03-01',
      to: '2026-02-28',
    })
  })

  it('umfasst längere Zeiträume vollständig', () => {
    expect(timelineRange({ kind: 'custom', from: '2025-01-15', to: '2026-12-05' })).toEqual({
      from: '2025-01-01',
      to: '2026-12-31',
    })
  })
})

describe('followPeriod', () => {
  const year = { from: '2026-01-01', to: '2026-12-31' }

  it('behält die gezeigten Monate, solange der Zeitraum darin liegt', () => {
    expect(followPeriod(year, periodContaining('month', '2026-09-01'))).toEqual(year)
  })

  it('verschiebt sie, wenn der Zeitraum außerhalb liegt', () => {
    expect(followPeriod(year, periodContaining('month', '2027-01-01'))).toEqual({
      from: '2026-02-01',
      to: '2027-01-31',
    })
  })
})
