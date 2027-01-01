import { useState, type DragEvent } from 'react'
import { Drawer } from '../../components/Drawer'
import { plural } from '../../components/format'
import { categoryLabel, type Category } from '../categories/api'
import {
  useApplyRules,
  useDeleteRule,
  useReorderRules,
  useRules,
  useSaveRule,
  useSetRuleActive,
  type Rule,
} from './api'
import { describeCondition } from './conditions'
import { RuleForm, type RuleDraftInput } from './RuleForm'

const NEW_RULE: RuleDraftInput = {
  name: '',
  category_id: null,
  priority: 100,
  active: true,
  conditions: [{ field: 'counterparty', operator: 'contains', value: '' }],
}

type Editing = { kind: 'new' } | { kind: 'edit'; rule: Rule } | null

function move(ids: readonly number[], from: number, to: number): number[] {
  const next = [...ids]
  const [moved] = next.splice(from, 1)
  next.splice(to, 0, moved)
  return next
}

/** Rules in priority order: drag & drop (or the arrows) to reorder, first match wins. */
export function RulesPanel({ categories }: { categories: readonly Category[] }) {
  const rules = useRules()
  const [editing, setEditing] = useState<Editing>(null)
  const [dragIndex, setDragIndex] = useState<number | null>(null)
  const [overIndex, setOverIndex] = useState<number | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const save = useSaveRule()
  const reorder = useReorderRules()
  const setActive = useSetRuleActive()
  const remove = useDeleteRule()
  const apply = useApplyRules()

  if (rules.isPending) {
    return <p>Lade Regeln …</p>
  }
  if (rules.isError) {
    return <p role="alert">{rules.error.message}</p>
  }
  const ids = rules.data.map((rule) => rule.id)

  function reorderTo(from: number, to: number) {
    if (from !== to) {
      reorder.mutate(move(ids, from, to))
    }
  }

  function dropOn(event: DragEvent, index: number) {
    event.preventDefault()
    if (dragIndex !== null) {
      reorderTo(dragIndex, index)
    }
    setDragIndex(null)
    setOverIndex(null)
  }

  const title =
    editing?.kind === 'edit' ? `Regel „${editing.rule.name}“ bearbeiten` : 'Neue Regel'
  const error = reorder.error ?? setActive.error ?? remove.error ?? apply.error

  return (
    <section className="panel" aria-label="Regeln">
      <div className="toolbar">
        <div className="actions">
          <button
            type="button"
            className="primary"
            onClick={() => {
              save.reset()
              setMessage(null)
              setEditing({ kind: 'new' })
            }}
          >
            Neue Regel
          </button>
          <button
            type="button"
            disabled={apply.isPending}
            onClick={() => {
              apply.mutate(undefined, {
                onSuccess: (count) => {
                  setMessage(`Regeln angewendet: ${plural(count, 'Umsatz', 'Umsätze')} geändert.`)
                },
              })
            }}
          >
            Regeln jetzt anwenden
          </button>
        </div>
      </div>
      {message !== null && (
        <p role="status" className="status-message">
          {message}
        </p>
      )}
      {error !== null && (
        <p role="alert" className="notice notice--error">
          {error.message}
        </p>
      )}

      {editing !== null && (
        <Drawer
          key={editing.kind === 'edit' ? editing.rule.id : 'new'}
          label={title}
          onClose={() => {
            setEditing(null)
          }}
        >
          <RuleForm
            title={title}
            initial={editing.kind === 'edit' ? editing.rule : NEW_RULE}
            ruleId={editing.kind === 'edit' ? editing.rule.id : null}
            categories={categories}
            saving={save.isPending}
            error={save.error}
            onSave={(draft) => {
              save.mutate(
                { draft, ruleId: editing.kind === 'edit' ? editing.rule.id : null },
                {
                  onSuccess: ({ rule, changed }) => {
                    setEditing(null)
                    setMessage(
                      `Regel „${rule.name}“ gespeichert. ${plural(changed, 'Umsatz wurde', 'Umsätze wurden')} neu zugeordnet.`,
                    )
                  },
                },
              )
            }}
            onCancel={() => {
              setEditing(null)
            }}
          />
        </Drawer>
      )}

      {rules.data.length === 0 ? (
        <p>Noch keine Regeln. Regeln lassen sich auch direkt aus einem Umsatz erstellen.</p>
      ) : (
        <ol className="rule-list">
          {rules.data.map((rule, index) => (
            <li
              key={rule.id}
              className={[
                'rule',
                rule.active ? '' : 'rule--inactive',
                overIndex === index && dragIndex !== index ? 'rule--drop-target' : '',
              ].join(' ')}
              draggable
              onDragStart={(event) => {
                event.dataTransfer.effectAllowed = 'move'
                // Firefox/WebKitGTK only start a drag with data set.
                event.dataTransfer.setData('text/plain', String(rule.id))
                setDragIndex(index)
              }}
              onDragOver={(event) => {
                event.preventDefault()
                setOverIndex(index)
              }}
              onDragEnd={() => {
                setDragIndex(null)
                setOverIndex(null)
              }}
              onDrop={(event) => {
                dropOn(event, index)
              }}
            >
              <span className="rule__handle" aria-hidden="true">
                ⠿
              </span>
              <span className="rule__position">{index + 1}.</span>
              <div className="rule__body">
                <strong>{rule.name}</strong>
                {!rule.active && <span className="badge">inaktiv</span>}
                <div className="note">
                  {rule.conditions.map(describeCondition).join(' und ')} →{' '}
                  {categoryLabel(categories, rule.category_id)}
                </div>
              </div>
              <div className="row-actions">
                <button
                  type="button"
                  className="link"
                  aria-label={`${rule.name} nach oben`}
                  disabled={index === 0 || reorder.isPending}
                  onClick={() => {
                    reorderTo(index, index - 1)
                  }}
                >
                  ↑
                </button>
                <button
                  type="button"
                  className="link"
                  aria-label={`${rule.name} nach unten`}
                  disabled={index === rules.data.length - 1 || reorder.isPending}
                  onClick={() => {
                    reorderTo(index, index + 1)
                  }}
                >
                  ↓
                </button>
                <label className="checkbox">
                  <input
                    type="checkbox"
                    checked={rule.active}
                    aria-label={`${rule.name} aktiv`}
                    onChange={(event) => {
                      setActive.mutate({ ruleId: rule.id, active: event.target.checked })
                    }}
                  />
                  aktiv
                </label>
                <button
                  type="button"
                  className="link"
                  onClick={() => {
                    save.reset()
                    setMessage(null)
                    setEditing({ kind: 'edit', rule })
                  }}
                >
                  Bearbeiten
                </button>
                <button
                  type="button"
                  className="link"
                  onClick={() => {
                    if (
                      window.confirm(
                        `Regel „${rule.name}“ löschen? Ihre Umsätze behalten ihre Kategorie, bis eine andere Regel auf sie zutrifft.`,
                      )
                    ) {
                      remove.mutate(rule.id, {
                        onSuccess: () => {
                          setMessage(`Regel „${rule.name}“ gelöscht.`)
                        },
                      })
                    }
                  }}
                >
                  Löschen
                </button>
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
