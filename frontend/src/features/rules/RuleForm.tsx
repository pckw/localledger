import { useId, useState } from 'react'
import { formatCount, plural } from '../../components/format'
import { CategoryOptions } from '../categories/CategoryOptions'
import type { Category } from '../categories/api'
import { useTestRule, type RuleDraft } from './api'
import { ConditionEditor } from './ConditionEditor'
import { isConditionComplete } from './conditions'

/** A rule being edited; `category_id` is unset until chosen. */
export interface RuleDraftInput extends Omit<RuleDraft, 'category_id'> {
  category_id: number | null
}

interface RuleFormProps {
  title: string
  initial: RuleDraftInput
  /** Set when editing an existing rule (its own effect is ignored when testing). */
  ruleId: number | null
  categories: readonly Category[]
  saving: boolean
  error: Error | null
  onSave: (draft: RuleDraft) => void
  onCancel: () => void
}

/** Name, conditions and category of a rule, with "Testen" against all transactions. */
export function RuleForm({
  title,
  initial,
  ruleId,
  categories,
  saving,
  error,
  onSave,
  onCancel,
}: RuleFormProps) {
  const id = useId()
  const [draft, setDraft] = useState<RuleDraftInput>(initial)
  const test = useTestRule()
  const ready: RuleDraft | null =
    draft.category_id !== null &&
    draft.name.trim() !== '' &&
    draft.conditions.length > 0 &&
    draft.conditions.every(isConditionComplete)
      ? { ...draft, name: draft.name.trim(), category_id: draft.category_id }
      : null

  function update(next: RuleDraftInput) {
    setDraft(next)
    test.reset()
  }

  const shownError = error ?? test.error

  return (
    <section className="panel rule-panel" aria-labelledby={`${id}-heading`}>
      <h2 id={`${id}-heading`}>{title}</h2>
      <p className="hint">
        Umsätze, auf die alle Bedingungen zutreffen, bekommen diese Kategorie. Die erste passende
        Regel gewinnt. Manuell gesetzte Kategorien bleiben unverändert.
      </p>
      <div className="form-row">
        <label htmlFor={`${id}-name`}>Name</label>
        <input
          id={`${id}-name`}
          value={draft.name}
          onChange={(event) => {
            update({ ...draft, name: event.target.value })
          }}
        />
      </div>
      <h3>Wenn</h3>
      <ConditionEditor
        conditions={draft.conditions}
        onChange={(conditions) => {
          update({ ...draft, conditions })
        }}
      />
      <div className="form-row">
        <label htmlFor={`${id}-category`}>Dann Kategorie</label>
        <select
          id={`${id}-category`}
          value={draft.category_id === null ? '' : String(draft.category_id)}
          onChange={(event) => {
            update({ ...draft, category_id: Number(event.target.value) })
          }}
        >
          <option value="" disabled>
            Kategorie wählen …
          </option>
          <CategoryOptions categories={categories} keepId={draft.category_id} />
        </select>
      </div>
      <label className="checkbox">
        <input
          type="checkbox"
          checked={draft.active}
          onChange={(event) => {
            update({ ...draft, active: event.target.checked })
          }}
        />
        Aktiv
      </label>

      {test.isSuccess && (
        <p role="status">
          Trifft {plural(test.data.matching_count, 'Umsatz', 'Umsätze')}. Bei{' '}
          {formatCount(test.data.would_change_count)} davon ändert sich die Kategorie.
        </p>
      )}
      {shownError !== null && (
        <p role="alert" className="notice notice--error">
          {shownError.message}
        </p>
      )}

      <div className="actions">
        <button
          type="button"
          disabled={ready === null || test.isPending}
          onClick={() => {
            if (ready !== null) {
              test.mutate({ draft: ready, ruleId })
            }
          }}
        >
          Testen
        </button>
        <button
          type="button"
          className="primary"
          disabled={ready === null || saving}
          onClick={() => {
            if (ready !== null) {
              onSave(ready)
            }
          }}
        >
          Speichern und anwenden
        </button>
        <button type="button" onClick={onCancel} disabled={saving}>
          Abbrechen
        </button>
      </div>
    </section>
  )
}
