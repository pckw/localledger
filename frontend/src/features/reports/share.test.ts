import { expect, it } from 'vitest'
import { formatShare } from './share'

it('formatiert Anteile', () => {
  expect(formatShare(0.1234).replace(/\s/g, ' ')).toBe('12,3 %')
})
