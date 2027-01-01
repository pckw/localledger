import { describe, expect, it } from 'vitest'
import { readSessionToken } from './session'

function docWith(content: string | null): Document {
  const doc = document.implementation.createHTMLDocument('test')
  if (content !== null) {
    const meta = doc.createElement('meta')
    meta.name = 'localledger-token'
    meta.content = content
    doc.head.appendChild(meta)
  }
  return doc
}

describe('readSessionToken', () => {
  it('liest das vom Backend eingesetzte Token', () => {
    expect(readSessionToken(docWith('abc123'))).toBe('abc123')
  })

  it('liefert null, wenn der Platzhalter nicht ersetzt wurde (Dev-Modus)', () => {
    expect(readSessionToken(docWith('__LOCALLEDGER_TOKEN__'))).toBeNull()
  })

  it('liefert null ohne Meta-Tag', () => {
    expect(readSessionToken(docWith(null))).toBeNull()
  })
})
