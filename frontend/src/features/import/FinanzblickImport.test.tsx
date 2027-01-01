import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Schemas } from '../../api/types'
import { mockApi } from '../../test/fetchMock'
import { renderWithClient } from '../../test/render'
import { FinanzblickImport } from './FinanzblickImport'

const preview: Schemas['FinanzblickPreviewOut'] = {
  preview_id: 'f1',
  accounts: [{ account: 'DE00', row_count: 3, matches_app_account: false }],
  selected_account: 'DE00',
  app_account_number: '999999999',
  needs_account_confirmation: true,
  new_count: 3,
  duplicate_count: 0,
  other_source_count: 0,
  split_count: 0,
  period_start: '2026-01-02',
  period_end: '2026-01-05',
  errors: [],
  categories: [
    {
      parent: 'Freizeit',
      name: 'Gastro',
      count: 2,
      total_cents: -6000,
      suggested_category_id: null,
      suggested_kind: 'expense',
    },
    {
      parent: 'Miete',
      name: 'Miete',
      count: 1,
      total_cents: 78600,
      suggested_category_id: 2,
      suggested_kind: 'income',
    },
  ],
  problems: [],
  can_commit: true,
}

const category = (id: number, name: string, parent_id: number | null) => ({
  id,
  name,
  parent_id,
  kind: 'expense',
  color: null,
  sort_order: id,
  archived: false,
  running_cost: false,
  running_cost_manual_cents: null,
  running_cost_manual_year_cents: null,
  transaction_count: 0,
  rule_count: 0,
})

describe('FinanzblickImport', () => {
  it('ordnet Kategorien zu oder legt neue an und importiert', async () => {
    const { calls } = mockApi({
      'GET /api/categories': () => [category(1, 'Wohnen', null), category(2, 'Miete', 1)],
      'POST /api/imports/finanzblick/preview': () => preview,
      'POST /api/imports/finanzblick/f1/commit': () => ({
        new_count: 3,
        updated_count: 0,
        created_categories: 2,
        uncategorized_count: 0,
      }),
    })

    renderWithClient(<FinanzblickImport />)
    fireEvent.change(screen.getByLabelText('Datei auswählen …'), {
      target: { files: [new File(['x'], 'Buchungsliste.csv')] },
    })

    const target = await screen.findByLabelText('Ziel für Freizeit › Gastro')
    expect((target as HTMLSelectElement).value).toBe('new')
    await waitFor(() => {
      expect(screen.getByLabelText<HTMLSelectElement>('Ziel für Miete').value).toBe('2')
    })
    fireEvent.change(screen.getByLabelText('Name der neuen Kategorie für Freizeit › Gastro'), {
      target: { value: 'Restaurant' },
    })

    const submit = screen.getByRole('button', { name: '3 Umsätze importieren' })
    expect((submit as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(screen.getByLabelText('Es ist dasselbe Konto, trotzdem importieren'))
    fireEvent.click(submit)

    expect(await screen.findByText(/3 neue Umsätze importiert/)).toBeDefined()
    const body = calls.find((c) => c.key === 'POST /api/imports/finanzblick/f1/commit')?.init?.body
    expect(typeof body === 'string' ? JSON.parse(body) : null).toEqual({
      account: 'DE00',
      mappings: [
        {
          parent: 'Freizeit',
          name: 'Gastro',
          action: 'new',
          new_name: 'Restaurant',
          new_parent: 'Freizeit',
          new_kind: 'expense',
        },
        { parent: 'Miete', name: 'Miete', action: 'existing', category_id: 2 },
      ],
      confirm_account: true,
      account_name: null,
      update_existing: true,
    })
  })
})
