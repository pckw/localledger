import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { Schemas } from '../../api/types'
import { renderWithClient } from '../../test/render'
import { mockApi } from '../../test/fetchMock'
import { ImportPage } from './ImportPage'

function filePreview(overrides: Partial<Schemas['FilePreviewOut']>): Schemas['FilePreviewOut'] {
  return {
    file_name: 'Umsatzübersicht_Q1.csv',
    file_sha256: 'a',
    format_id: 'umsatzuebersicht',
    account_number: '999999999',
    exported_at: '2026-04-01T10:00:00',
    balance_cents: 100000,
    balance_date: '2026-03-31',
    rows_total: 300,
    new_count: 290,
    duplicate_count: 0,
    pending_skipped: 2,
    other_source_count: 0,
    errors: [],
    period_start: '2026-01-02',
    period_end: '2026-03-31',
    already_imported: false,
    duplicate_in_run: false,
    fatal_error: null,
    ...overrides,
  }
}

const preview: Schemas['ImportPreviewOut'] = {
  preview_id: 'p1',
  files: [
    filePreview({}),
    filePreview({
      file_name: 'Umsatzübersicht_Q3.csv',
      file_sha256: 'b',
      new_count: 150,
      duplicate_count: 10,
      errors: [{ line_number: 17, message: 'Betrag ist ungültig.' }],
      period_start: '2026-07-01',
      period_end: '2026-09-30',
    }),
  ],
  account_number: '999999999',
  account_exists: false,
  new_count: 440,
  duplicate_count: 10,
  pending_skipped: 4,
  error_count: 1,
  period_start: '2026-01-02',
  period_end: '2026-09-30',
  gaps: [
    { year: 2026, month: 4 },
    { year: 2026, month: 5 },
    { year: 2026, month: 6 },
  ],
  possible_duplicates: [],
  problems: [],
  can_commit: true,
}

const batch: Schemas['ImportBatchOut'] = {
  id: 1,
  account_id: 1,
  file_name: 'Umsatzübersicht_Q1.csv',
  exported_at: '2026-04-01T10:00:00',
  imported_at: '2026-12-19T17:00:00',
  balance_cents: 100000,
  balance_date: '2026-03-31',
  rows_total: 300,
  rows_new: 290,
  rows_duplicate: 0,
  rows_pending_skipped: 2,
}

const navigate = vi.fn()

function renderPage() {
  return renderWithClient(<ImportPage />, { navigate })
}

function chooseFiles(...names: string[]) {
  const input = screen.getByLabelText('Dateien auswählen …')
  const files = names.map((name) => new File(['x'], name, { type: 'text/csv' }))
  fireEvent.change(input, { target: { files } })
}

describe('ImportPage', () => {
  it('importiert mehrere Dateien über Vorschau und Bestätigung', async () => {
    let history: Schemas['ImportBatchOut'][] = []
    const { calls } = mockApi({
      'GET /api/imports': () => history,
      'POST /api/imports/preview': () => preview,
      'POST /api/imports/p1/commit': () => {
        history = [batch]
        return { account_id: 1, batch_ids: [1, 2], new_count: 440, uncategorized_count: 12 }
      },
    })

    renderPage()
    expect(await screen.findByText('Noch keine Dateien importiert.')).toBeDefined()

    chooseFiles('Umsatzübersicht_Q1.csv', 'Umsatzübersicht_Q3.csv')

    expect(await screen.findByRole('heading', { name: 'Vorschau' })).toBeDefined()
    const upload = calls.find((call) => call.key === 'POST /api/imports/preview')
    const form = upload?.init?.body
    expect(form instanceof FormData ? form.getAll('files').length : 0).toBe(2)

    expect(screen.getByText('02.01.2026 bis 30.09.2026')).toBeDefined()
    expect(screen.getByText('April 2026, Mai 2026, Juni 2026')).toBeDefined()
    expect(screen.getByText('Zeile 17: Betrag ist ungültig.')).toBeDefined()

    const name = screen.getByLabelText('Name des Kontos')
    fireEvent.change(name, { target: { value: '  Mein Giro ' } })
    fireEvent.click(screen.getByRole('button', { name: '440 Umsätze importieren' }))

    expect(await screen.findByText('440 neue Umsätze importiert.')).toBeDefined()
    expect(screen.getByText(/12 Umsätze sind noch\s+unkategorisiert/)).toBeDefined()
    fireEvent.click(screen.getByRole('button', { name: 'Jetzt kategorisieren' }))
    expect(navigate).toHaveBeenCalledWith({
      view: 'transactions',
      filter: { category: 'none' },
      mode: 'groups',
    })
    const commit = calls.find((call) => call.key === 'POST /api/imports/p1/commit')
    const commitBody = commit?.init?.body
    expect(typeof commitBody === 'string' ? JSON.parse(commitBody) : null).toEqual({
      account_name: 'Mein Giro',
    })

    // History is reloaded after the commit.
    expect(await screen.findByRole('cell', { name: 'Umsatzübersicht_Q1.csv' })).toBeDefined()
  })

  it('zeigt Probleme und sperrt den Import', async () => {
    mockApi({
      'GET /api/imports': () => [],
      'POST /api/imports/preview': () => ({
        ...preview,
        account_exists: true,
        problems: ['Die Datei gehört zu Konto 555555555, importiert ist Konto 999999999.'],
        can_commit: false,
      }),
    })

    renderPage()
    chooseFiles('fremd.csv')

    expect(await screen.findByRole('heading', { name: 'Import nicht möglich' })).toBeDefined()
    expect(screen.getByText(/gehört zu Konto 555555555/)).toBeDefined()
    const button = screen.getByRole('button', { name: /importieren$/ })
    expect((button as HTMLButtonElement).disabled).toBe(true)
    expect(screen.queryByLabelText('Name des Kontos')).toBeNull()
  })

  it('bietet keinen Import an, wenn nichts neu ist', async () => {
    mockApi({
      'GET /api/imports': () => [],
      'POST /api/imports/preview': () => ({
        ...preview,
        account_exists: true,
        new_count: 0,
        duplicate_count: 450,
        files: [filePreview({ new_count: 0, duplicate_count: 300, already_imported: true })],
      }),
    })

    renderPage()
    chooseFiles('a.csv')

    const button = await screen.findByRole('button', { name: 'Keine neuen Umsätze' })
    expect((button as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByText('Diese Datei wurde bereits importiert.')).toBeDefined()
  })

  it('verwirft eine Vorschau', async () => {
    const { calls } = mockApi({
      'GET /api/imports': () => [],
      'POST /api/imports/preview': () => preview,
      'DELETE /api/imports/p1': () => undefined,
    })

    renderPage()
    chooseFiles('a.csv')
    fireEvent.click(await screen.findByRole('button', { name: 'Verwerfen' }))

    expect(screen.getByLabelText('Dateien auswählen …')).toBeDefined()
    await waitFor(() => {
      expect(calls.some((call) => call.key === 'DELETE /api/imports/p1')).toBe(true)
    })
  })

  it('zeigt Fehler der API beim Bestätigen', async () => {
    mockApi({
      'GET /api/imports': () => [],
      'POST /api/imports/preview': () => preview,
    })

    renderPage()
    chooseFiles('a.csv')
    fireEvent.click(await screen.findByRole('button', { name: '440 Umsätze importieren' }))

    expect(await screen.findByText('Unerwartet: POST /api/imports/p1/commit')).toBeDefined()
    expect(screen.getByRole('heading', { name: 'Vorschau' })).toBeDefined()
  })
})
