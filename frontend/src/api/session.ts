/** Header and token handling for the local API (ADR 0008). */

export const TOKEN_HEADER = 'X-LocalLedger-Token'
export const TOKEN_META_NAME = 'localledger-token'
export const TOKEN_PLACEHOLDER = '__LOCALLEDGER_TOKEN__'

/**
 * Token the backend inserted into index.html, or null in development mode
 * (Vite serves the page and its proxy adds the header instead).
 */
export function readSessionToken(doc: Document = document): string | null {
  const meta = doc.querySelector<HTMLMetaElement>(`meta[name="${TOKEN_META_NAME}"]`)
  const token = meta?.content.trim() ?? ''
  if (token === '' || token === TOKEN_PLACEHOLDER) {
    return null
  }
  return token
}
