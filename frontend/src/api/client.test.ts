import { describe, expect, it } from 'vitest'
import { resolveApiPath } from './client'

describe('resolveApiPath', () => {
  it('bleibt ohne Unterpfad unverändert', () => {
    expect(resolveApiPath('/api/rules?a=1&a=2', 'http://127.0.0.1:8123/')).toBe(
      '/api/rules?a=1&a=2',
    )
  })

  it('ergänzt den Unterpfad der Seite', () => {
    expect(resolveApiPath('/api/rules', 'http://raspberrypi/finanzplaner/')).toBe(
      '/finanzplaner/api/rules',
    )
  })
})
