import { useState } from 'react'
import {
  centsToEuroInput,
  defaultCondition,
  FIELD_LABELS,
  FIELDS,
  OPERATOR_LABELS,
  operatorsFor,
  parseEuroToCents,
  type Condition,
  type RuleField,
  type RuleOperator,
} from './conditions'

/** Euro input that stores cents as string (empty string while invalid). */
function EuroInput({
  label,
  cents,
  onChange,
}: {
  label: string
  cents: string
  onChange: (cents: string) => void
}) {
  const [text, setText] = useState(cents === '' ? '' : centsToEuroInput(Number(cents)))
  const parsed = parseEuroToCents(text)
  return (
    <span className="euro-input">
      <input
        aria-label={label}
        inputMode="decimal"
        value={text}
        aria-invalid={text !== '' && parsed === null}
        onChange={(event) => {
          setText(event.target.value)
          const value = parseEuroToCents(event.target.value)
          onChange(value === null ? '' : String(value))
        }}
      />
      €
    </span>
  )
}

function ValueInput({
  condition,
  label,
  onChange,
}: {
  condition: Condition
  label: string
  onChange: (value: string) => void
}) {
  if (condition.field === 'direction') {
    return (
      <select
        aria-label={`Wert für ${label}`}
        value={condition.value}
        onChange={(event) => {
          onChange(event.target.value)
        }}
      >
        <option value="expense">Ausgabe</option>
        <option value="income">Einnahme</option>
      </select>
    )
  }
  if (condition.field === 'amount' && condition.operator === 'between') {
    const [min = '', max = ''] = condition.value.split(':')
    return (
      <>
        <EuroInput
          label={`Mindestbetrag für ${label}`}
          cents={min}
          onChange={(value) => {
            onChange(`${value}:${max}`)
          }}
        />
        und
        <EuroInput
          label={`Höchstbetrag für ${label}`}
          cents={max}
          onChange={(value) => {
            onChange(`${min}:${value}`)
          }}
        />
      </>
    )
  }
  if (condition.field === 'amount') {
    return <EuroInput label={`Wert für ${label}`} cents={condition.value} onChange={onChange} />
  }
  return (
    <input
      aria-label={`Wert für ${label}`}
      value={condition.value}
      onChange={(event) => {
        onChange(event.target.value)
      }}
    />
  )
}

interface ConditionEditorProps {
  conditions: readonly Condition[]
  onChange: (conditions: Condition[]) => void
}

/** All conditions of a rule (combined with AND). */
export function ConditionEditor({ conditions, onChange }: ConditionEditorProps) {
  function replace(index: number, next: Condition) {
    onChange(conditions.map((c, i) => (i === index ? next : c)))
  }

  return (
    <div>
      <ul className="conditions">
        {conditions.map((condition, index) => {
          const label = `Bedingung ${String(index + 1)}`
          const operators = operatorsFor(condition.field)
          return (
            // Conditions have no identity; field and operator in the key reset the
            // value inputs when either changes.
            <li key={`${String(index)}-${condition.field}-${condition.operator}`} className="condition">
              {index > 0 && <span className="condition__and">und</span>}
              <select
                aria-label={`Feld für ${label}`}
                value={condition.field}
                onChange={(event) => {
                  replace(index, defaultCondition(event.target.value as RuleField))
                }}
              >
                {FIELDS.map((field) => (
                  <option key={field} value={field}>
                    {FIELD_LABELS[field]}
                  </option>
                ))}
              </select>
              {operators.length > 1 ? (
                <select
                  aria-label={`Vergleich für ${label}`}
                  value={condition.operator}
                  onChange={(event) => {
                    replace(index, {
                      ...condition,
                      operator: event.target.value as RuleOperator,
                      value: condition.field === 'amount' ? '' : condition.value,
                    })
                  }}
                >
                  {operators.map((operator) => (
                    <option key={operator} value={operator}>
                      {OPERATOR_LABELS[operator]}
                    </option>
                  ))}
                </select>
              ) : (
                <span>{OPERATOR_LABELS[condition.operator]}</span>
              )}
              <ValueInput
                condition={condition}
                label={label}
                onChange={(value) => {
                  replace(index, { ...condition, value })
                }}
              />
              {conditions.length > 1 && (
                <button
                  type="button"
                  className="link"
                  aria-label={`${label} entfernen`}
                  onClick={() => {
                    onChange(conditions.filter((_, i) => i !== index))
                  }}
                >
                  Entfernen
                </button>
              )}
            </li>
          )
        })}
      </ul>
      <button
        type="button"
        onClick={() => {
          onChange([...conditions, defaultCondition('purpose')])
        }}
      >
        Bedingung hinzufügen
      </button>
    </div>
  )
}
