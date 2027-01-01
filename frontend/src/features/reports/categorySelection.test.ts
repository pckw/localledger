import { expect, it } from 'vitest'
import { toggleCategory } from './categorySelection'

const all = [null, 1, 2, 3]

it('schaltet einzelne Kategorien um', () => {
  expect(toggleCategory(new Set(), 1, [1, 2, 3], all)).toEqual(new Set([1]))
  expect(toggleCategory(new Set([1]), 1, [1, 2, 3], all)).toEqual(new Set())
})

it('blendet bei einer einzigen gewählten auch Kategorien ohne Umsätze im Zeitraum aus', () => {
  expect(toggleCategory(new Set(), 1, [1, 2], all)).toEqual(new Set([null, 1, 3]))
  expect(toggleCategory(new Set(all), 2, [1, 2], all)).toEqual(new Set([null, 1, 3]))
})

it('merkt sich nichts Zusätzliches, wenn es nur eine Kategorie gibt', () => {
  expect(toggleCategory(new Set([1]), 1, [1], all)).toEqual(new Set())
})
