import { describe, expect, it } from 'vitest'
import { defaultAnchor, panRange, zoomRange } from './axisZoom'

const full = { min: -100, max: 300 }

describe('zoomRange', () => {
  it('vergrößert um den Ankerwert', () => {
    expect(zoomRange(full, full, 0.5, 0)).toEqual({ min: -50, max: 150 })
    expect(zoomRange(full, full, 0.5, 300)).toEqual({ min: 100, max: 300 })
  })

  it('bleibt beim Verkleinern im gesamten Bereich', () => {
    expect(zoomRange({ min: 200, max: 300 }, full, 2, 200)).toEqual({ min: 100, max: 300 })
    expect(zoomRange({ min: -50, max: 150 }, full, 2, 0)).toBeNull()
  })

  it('begrenzt die Vergrößerung', () => {
    expect(zoomRange(full, full, 0.000001, 0)).toEqual({ min: -0.5, max: 1.5 })
  })
})

it('verschiebt den Ausschnitt nur innerhalb des gesamten Bereichs', () => {
  const range = { min: 0, max: 100 }
  expect(panRange(range, full, 50)).toEqual({ min: 50, max: 150 })
  expect(panRange(range, full, 900)).toEqual({ min: 200, max: 300 })
  expect(panRange(range, full, -900)).toEqual({ min: -100, max: 0 })
  expect(panRange(full, full, 50)).toBeNull()
})

it('nimmt null als Anker, solange es sichtbar ist', () => {
  expect(defaultAnchor(full)).toBe(0)
  expect(defaultAnchor({ min: 100, max: 200 })).toBe(150)
})
