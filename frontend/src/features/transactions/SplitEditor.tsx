import { useId, useRef, useState } from 'react'
import { formatCents } from '../../components/format'
import { CategoryOptions } from '../categories/CategoryOptions'
import type { Category } from '../categories/api'
import { useRemoveSplit, useSaveSplit, useSplit } from './api'
import {
  emptyPart,
  initialParts,
  parsePartAmount,
  partAmountInput,
  readyParts,
  remainingCents,
  type PartDraft,
  type Split,
} from './split'

interface SplitEditorProps {
  /** The transaction to split or any part of a split one. */
  transactionId: number
  categories: readonly Category[]
  onClose: () => void
}

/** Distribute the amount of one transaction over several ones. */
export function SplitEditor({ transactionId, categories, onClose }: SplitEditorProps) {
  const split = useSplit(transactionId)
  if (split.isPending) {
    return <p>Lade Aufteilung …</p>
  }
  if (split.isError) {
    return <p role="alert">{split.error.message}</p>
  }
  return <SplitForm split={split.data} categories={categories} onClose={onClose} />
}

function SplitForm({
  split,
  categories,
  onClose,
}: {
  split: Split
  categories: readonly Category[]
  onClose: () => void
}) {
  const id = useId()
  const { original } = split
  const total = original.amount_cents
  const isSplit = split.parts.length > 0
  const [parts, setParts] = useState<readonly PartDraft[]>(() => initialParts(split))
  const nextKey = useRef(parts.length)
  const save = useSaveSplit()
  const remove = useRemoveSplit()
  const pending = save.isPending || remove.isPending
  const error = save.error ?? remove.error
  const rest = remainingCents(parts, total)
  const ready = readyParts(parts, total)

  function update(key: number, change: Partial<PartDraft>) {
    setParts(parts.map((part) => (part.key === key ? { ...part, ...change } : part)))
  }

  /** The amount that makes all parts add up; `null` if it cannot be offered. */
  function fillAmount(part: PartDraft): number | null {
    const others = parts.filter((other) => other.key !== part.key)
    const cents = remainingCents(others, total)
    return rest === 0 || cents === 0 ? null : cents
  }

  return (
    <form
      className="split-editor"
      aria-labelledby={`${id}-heading`}
      onSubmit={(event) => {
        event.preventDefault()
        if (ready !== null) {
          save.mutate({ id: original.id, parts: ready }, { onSuccess: onClose })
        }
      }}
    >
      <h2 id={`${id}-heading`}>
        {formatCents(total)} aufteilen: {original.counterparty || 'Umsatz'}
      </h2>
      <p className="hint">
        Jeder Teil wird zu einer eigenen Buchung. Beträge ohne Vorzeichen zählen als{' '}
        {total < 0
          ? 'Ausgabe, mit „+“ als Einnahme (z. B. Pfand)'
          : 'Einnahme, mit „-“ als Ausgabe (z. B. Gebühren)'}
        .
      </p>
      <ol className="split-parts">
        {parts.map((part, index) => {
          const name = `Teil ${String(index + 1)}`
          const fill = fillAmount(part)
          const invalid = part.amount.trim() !== '' && !parsePartAmount(part.amount, total)
          return (
            <li key={part.key}>
              <span className="euro-input">
                <input
                  inputMode="decimal"
                  aria-label={`Betrag für ${name}`}
                  aria-invalid={invalid}
                  placeholder="0,00"
                  value={part.amount}
                  onChange={(event) => {
                    update(part.key, { amount: event.target.value })
                  }}
                />
                €
              </span>
              <select
                aria-label={`Kategorie für ${name}`}
                value={part.categoryId === null ? '' : String(part.categoryId)}
                onChange={(event) => {
                  const value = event.target.value
                  update(part.key, { categoryId: value === '' ? null : Number(value) })
                }}
              >
                <option value="">Ohne Kategorie</option>
                <CategoryOptions categories={categories} keepId={part.categoryId} />
              </select>
              <input
                className="split-parts__note"
                aria-label={`Notiz für ${name}`}
                placeholder="Notiz"
                value={part.note}
                onChange={(event) => {
                  update(part.key, { note: event.target.value })
                }}
              />
              {fill !== null && (
                <button
                  type="button"
                  className="link"
                  aria-label={`Rest für ${name} einsetzen`}
                  onClick={() => {
                    update(part.key, { amount: partAmountInput(fill, total) })
                  }}
                >
                  Rest einsetzen
                </button>
              )}
              {parts.length > 2 && (
                <button
                  type="button"
                  className="link"
                  aria-label={`${name} entfernen`}
                  onClick={() => {
                    setParts(parts.filter((other) => other.key !== part.key))
                  }}
                >
                  Entfernen
                </button>
              )}
            </li>
          )
        })}
      </ol>
      <p role="status">
        {rest === null
          ? 'Bitte gültige Beträge eingeben, z. B. 12,50.'
          : rest === 0
            ? 'Der Betrag ist vollständig verteilt.'
            : `Noch zu verteilen: ${formatCents(rest)}`}
      </p>
      {error !== null && (
        <p role="alert" className="notice notice--error">
          {error.message}
        </p>
      )}
      <div className="actions">
        <button
          type="button"
          onClick={() => {
            const part = emptyPart(nextKey.current)
            nextKey.current += 1
            const amount = rest === null || rest === 0 ? '' : partAmountInput(rest, total)
            setParts([...parts, { ...part, amount }])
          }}
        >
          Weiterer Teil
        </button>
        <button type="submit" className="primary" disabled={ready === null || pending}>
          Aufteilung speichern
        </button>
        <button type="button" disabled={pending} onClick={onClose}>
          Abbrechen
        </button>
        {isSplit && (
          <button
            type="button"
            className="danger"
            disabled={pending}
            onClick={() => {
              if (
                window.confirm(
                  `Aufteilung aufheben? Die ${String(split.parts.length)} Teile werden wieder zu einer Buchung über ${formatCents(total)}. Kategorien und Notizen der Teile gehen verloren.`,
                )
              ) {
                remove.mutate(original.id, { onSuccess: onClose })
              }
            }}
          >
            Aufteilung aufheben
          </button>
        )}
      </div>
    </form>
  )
}
