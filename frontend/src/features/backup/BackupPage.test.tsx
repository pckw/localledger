import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { mockApi } from '../../test/fetchMock'
import { renderWithClient } from '../../test/render'
import { BackupPage } from './BackupPage'

async function clickWhenEnabled(name: string) {
  const button = await screen.findByRole<HTMLButtonElement>('button', { name })
  await waitFor(() => {
    expect(button.disabled).toBe(false)
  })
  fireEvent.click(button)
}

describe('BackupPage', () => {
  it('lädt die Sicherung im Server-Modus über den Browser herunter', async () => {
    const { calls } = mockApi({
      'GET /api/backup': () => ({ download: true }),
      'GET /api/backup/download': () =>
        new Response('SQLite', {
          headers: {
            'Content-Disposition': 'attachment; filename="localledger-backup-2026.sqlite"',
          },
        }),
    })
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:test')
    const clicked: string[] = []
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      clicked.push(`${this.href} ${this.download}`)
    })

    renderWithClient(<BackupPage />)
    await clickWhenEnabled('Sicherung herunterladen')

    expect(
      await screen.findByText('Download gestartet: localledger-backup-2026.sqlite'),
    ).toBeDefined()
    expect(clicked).toEqual(['blob:test localledger-backup-2026.sqlite'])
    // Nothing is written on the server.
    expect(calls.map((call) => call.key)).not.toContain('POST /api/backup')
  })

  it('zeigt einen Fehler beim Herunterladen', async () => {
    mockApi({ 'GET /api/backup': () => ({ download: true }) })

    renderWithClient(<BackupPage />)
    await clickWhenEnabled('Sicherung herunterladen')

    expect((await screen.findByRole('alert')).textContent).toContain('/api/backup/download')
  })

  it('speichert eine Sicherung und zeigt den Pfad', async () => {
    mockApi({
      'GET /api/backup': () => ({ download: false }),
      'POST /api/backup': () => ({ path: '/Users/test/localledger-backup.sqlite' }),
    })

    renderWithClient(<BackupPage />)
    await clickWhenEnabled('Sicherung speichern …')

    expect(
      await screen.findByText('Gespeichert unter /Users/test/localledger-backup.sqlite'),
    ).toBeDefined()
  })

  it('meldet einen abgebrochenen Speicherdialog', async () => {
    mockApi({
      'GET /api/backup': () => ({ download: false }),
      'POST /api/backup': () => ({ path: null }),
    })

    renderWithClient(<BackupPage />)
    await clickWhenEnabled('Sicherung speichern …')

    expect(await screen.findByText(/Abgebrochen/)).toBeDefined()
  })

  it('stellt nach Rückfrage wieder her', async () => {
    vi.stubGlobal('confirm', vi.fn(() => true))
    const { calls } = mockApi({
      'POST /api/backup/restore': () => ({
        transaction_count: 4711,
        safety_copy: '/data/Sicherungen/vor-wiederherstellung.sqlite',
      }),
    })

    renderWithClient(<BackupPage />)
    const file = new File(['x'], 'alt.sqlite')
    fireEvent.change(screen.getByLabelText('Sicherungsdatei wählen …'), {
      target: { files: [file] },
    })

    expect(await screen.findByText('Wiederhergestellt: 4.711 Umsätze.')).toBeDefined()
    expect(screen.getByText(/vor-wiederherstellung\.sqlite/)).toBeDefined()
    const body = calls.find((c) => c.key === 'POST /api/backup/restore')?.init?.body
    expect(body instanceof FormData ? body.get('file') : null).toBeInstanceOf(File)
  })

  it('stellt ohne Bestätigung nichts wieder her', () => {
    vi.stubGlobal('confirm', vi.fn(() => false))
    const { calls } = mockApi({ 'GET /api/backup': () => ({ download: false }) })

    renderWithClient(<BackupPage />)
    fireEvent.change(screen.getByLabelText('Sicherungsdatei wählen …'), {
      target: { files: [new File(['x'], 'alt.sqlite')] },
    })

    expect(calls.filter((call) => call.key.startsWith('POST'))).toHaveLength(0)
  })
})
