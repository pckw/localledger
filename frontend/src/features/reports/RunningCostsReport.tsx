import { Fragment, useId, useState } from 'react'
import { useNavigation } from '../../app/navigation'
import { formatCents, formatCount, formatDate, plural } from '../../components/format'
import { useUpdateCategory } from '../categories/api'
import { useRunningCosts, type RunningCostRow, type RunningCosts } from './api'
import { manualValueInput, parseManualValue } from './manualValue'
import { rangeLabel } from './period'

const DEFAULT_MONTHS = 12

/** Text field for whole numbers from 1 to `available`, with buttons for single steps. */
function MonthsPicker({
  months,
  available,
  onChange,
}: {
  months: number
  available: number
  onChange: (months: number) => void
}) {
  const hintId = useId()
  // What is being typed; `null` shows the evaluated number of months.
  const [draft, setDraft] = useState<string | null>(null)
  const isValid = (text: string) => Number(text) >= 1 && Number(text) <= available
  const invalid = draft !== null && !isValid(draft)

  function step(next: number) {
    setDraft(null)
    onChange(next)
  }

  return (
    <div className="period-picker__nav" role="group" aria-label="Anzahl der Monate">
      <button
        type="button"
        aria-label="Einen Monat weniger"
        disabled={months <= 1}
        onClick={() => {
          step(months - 1)
        }}
      >
        −
      </button>
      <label className="checkbox">
        Mittelwert über die letzten
        <input
          type="text"
          inputMode="numeric"
          autoComplete="off"
          className="months-input"
          value={draft ?? String(months)}
          aria-invalid={invalid}
          aria-describedby={hintId}
          onChange={(event) => {
            const text = event.target.value
            if (!/^[0-9]*$/.test(text)) {
              return // whole numbers only
            }
            setDraft(text)
            if (isValid(text)) {
              onChange(Number(text))
            }
          }}
          onBlur={() => {
            setDraft(null)
          }}
        />
        {months === 1 ? 'Monat' : 'Monate'}
      </label>
      <button
        type="button"
        aria-label="Einen Monat mehr"
        disabled={months >= available}
        onClick={() => {
          step(months + 1)
        }}
      >
        +
      </button>
      <span id={hintId} className={invalid ? 'expense' : 'hint'}>
        Ganze Zahl von 1 bis {available}
      </span>
    </div>
  )
}

type Unit = 'month' | 'year'

/** What differs between the two value columns; saving one value also sets the other. */
const UNITS = {
  month: {
    label: 'Monatswert',
    value: (row: RunningCostRow) => row.monthly_cents,
    calculated: (row: RunningCostRow) => row.calculated_cents,
    changes: (cents: number) => ({ running_cost_manual_cents: cents }),
  },
  year: {
    label: 'Jahreswert',
    value: (row: RunningCostRow) => row.yearly_cents,
    calculated: (row: RunningCostRow) => row.calculated_year_cents,
    changes: (cents: number) => ({ running_cost_manual_year_cents: cents }),
  },
}

function ManualValueForm({
  row,
  unit,
  onDone,
}: {
  row: RunningCostRow
  unit: Unit
  onDone: () => void
}) {
  const { label, value, changes } = UNITS[unit]
  const [text, setText] = useState(manualValueInput(value(row), row.kind))
  const update = useUpdateCategory()
  const cents = parseManualValue(text, row.kind)

  return (
    <form
      className="inline-form manual-value"
      aria-label={`${label} für ${row.name} ändern`}
      onSubmit={(event) => {
        event.preventDefault()
        if (cents !== null) {
          update.mutate({ id: row.category_id, changes: changes(cents) }, { onSuccess: onDone })
        }
      }}
      onKeyDown={(event) => {
        if (event.key === 'Escape') {
          onDone()
        }
      }}
    >
      <span className="euro-input">
        <input
          type="text"
          inputMode="decimal"
          autoComplete="off"
          aria-label={`${label} für ${row.name}`}
          aria-invalid={cents === null}
          value={text}
          autoFocus
          onFocus={(event) => {
            event.target.select()
          }}
          onChange={(event) => {
            setText(event.target.value)
          }}
        />
        €
      </span>
      <button type="submit" className="primary" disabled={cents === null || update.isPending}>
        Speichern
      </button>
      <button type="button" onClick={onDone}>
        Abbrechen
      </button>
      {update.isError && <span role="alert">{update.error.message}</span>}
    </form>
  )
}

/** A monthly or yearly value; the user can replace the calculated one and go back to it. */
function EditableValue({ row, unit }: { row: RunningCostRow; unit: Unit }) {
  const { label, value, calculated } = UNITS[unit]
  const [editing, setEditing] = useState(false)
  const update = useUpdateCategory()

  if (editing) {
    return (
      <ManualValueForm
        row={row}
        unit={unit}
        onDone={() => {
          setEditing(false)
        }}
      />
    )
  }
  return (
    <>
      <div className="manual-value">
        {row.manual && <span className="badge badge--manual">manuell</span>}
        <span>{formatCents(value(row))}</span>
        <button
          type="button"
          className="toggle"
          aria-label={`${label} für ${row.name} ändern`}
          title={`${label} ändern`}
          onClick={() => {
            setEditing(true)
          }}
        >
          ✎
        </button>
      </div>
      {row.manual && (
        <div className="note manual-value">
          berechnet: {formatCents(calculated(row))}
          <button
            type="button"
            className="toggle"
            aria-label={`Berechneten ${label} für ${row.name} verwenden`}
            title="Berechnete Werte verwenden"
            disabled={update.isPending}
            onClick={() => {
              update.mutate({ id: row.category_id, changes: { running_cost_manual_cents: null } })
            }}
          >
            ↺
          </button>
        </div>
      )}
      {update.isError && <div role="alert">{update.error.message}</div>}
    </>
  )
}

function Row({
  row,
  isChild,
  replaced = false,
  maxAbs,
  expanded,
  onToggle,
  onDrillDown,
}: {
  row: RunningCostRow
  isChild: boolean
  /** Subcategory whose main category has a manual value, so it does not count itself. */
  replaced?: boolean
  maxAbs: number
  expanded: boolean
  onToggle: (() => void) | null
  onDrillDown: (row: RunningCostRow) => void
}) {
  const width = maxAbs === 0 ? 0 : Math.min(1, Math.abs(row.monthly_cents) / maxAbs) * 100
  return (
    <tr
      className={`report-row ${isChild ? 'report-row--child' : ''} ${replaced ? 'report-row--replaced' : ''}`}
      title={replaced ? 'Zählt nicht: Die Hauptkategorie hat einen manuellen Wert.' : undefined}
    >
      <th scope="row">
        <span className="report-row__name">
          {onToggle === null ? (
            <span className="toggle-placeholder" />
          ) : (
            <button
              type="button"
              className="toggle"
              aria-expanded={expanded}
              aria-label={`${row.name} ${expanded ? 'zuklappen' : 'aufklappen'}`}
              onClick={onToggle}
            >
              {expanded ? '▾' : '▸'}
            </button>
          )}
          {row.partial ? (
            // The transaction list would also show what is not counted here.
            <>
              {row.name}{' '}
              <span
                className="badge"
                title="Ein Teil der Umsätze dieser Hauptkategorie zählt nicht zu den laufenden Kosten."
              >
                teilweise
              </span>
            </>
          ) : (
            <button
              type="button"
              className="link"
              title="Umsätze anzeigen"
              onClick={() => {
                onDrillDown(row)
              }}
            >
              {row.name}
            </button>
          )}
        </span>
      </th>
      <td className="bar-cell" aria-hidden="true">
        <span
          className="bar"
          style={{
            width: `${String(width)}%`,
            background: row.color ?? (row.kind === 'income' ? 'var(--income)' : 'var(--expense)'),
          }}
        />
      </td>
      <td className="number">
        <EditableValue row={row} unit="month" />
      </td>
      <td className="number">
        <EditableValue row={row} unit="year" />
      </td>
      <td className="number">{formatCount(row.count)}</td>
    </tr>
  )
}

function CostsTable({
  data,
  period,
}: {
  data: RunningCosts
  period: NonNullable<RunningCosts['period']>
}) {
  const { navigate } = useNavigation()
  const [expanded, setExpanded] = useState<ReadonlySet<number>>(new Set())
  const maxAbs = Math.max(0, ...data.rows.map((row) => Math.abs(row.monthly_cents)))

  function toggle(id: number) {
    setExpanded((previous) => {
      const next = new Set(previous)
      if (!next.delete(id)) {
        next.add(id)
      }
      return next
    })
  }

  function drillDown(row: RunningCostRow) {
    navigate({
      view: 'transactions',
      filter: { from: period.start, to: period.end, category: row.category_id },
      mode: 'list',
    })
  }

  return (
    <table className="report">
      <thead>
        <tr>
          <th scope="col">Kategorie</th>
          <th scope="col" className="bar-cell">
            <span className="visually-hidden">Höhe als Balken</span>
          </th>
          <th scope="col" className="number">
            Ø pro Monat
          </th>
          <th scope="col" className="number">
            pro Jahr
          </th>
          <th scope="col" className="number">
            Anzahl
          </th>
        </tr>
      </thead>
      <tbody>
        {data.rows.map((row) => {
          const isOpen = expanded.has(row.category_id)
          return (
            <Fragment key={row.category_id}>
              <Row
                row={row}
                isChild={false}
                maxAbs={maxAbs}
                expanded={isOpen}
                onToggle={
                  row.children.length === 0
                    ? null
                    : () => {
                        toggle(row.category_id)
                      }
                }
                onDrillDown={drillDown}
              />
              {isOpen &&
                row.children.map((child) => (
                  <Row
                    key={child.category_id}
                    row={child}
                    isChild
                    replaced={row.manual}
                    maxAbs={maxAbs}
                    expanded={false}
                    onToggle={null}
                    onDrillDown={drillDown}
                  />
                ))}
            </Fragment>
          )
        })}
      </tbody>
      <tfoot>
        <tr>
          <th scope="row">Summe</th>
          <td />
          <td className="number">
            <div className="manual-value">
              {formatCents(data.monthly_cents)}
              <span className="toggle-placeholder" />
            </div>
          </td>
          <td className="number">
            <div className="manual-value">
              {formatCents(data.yearly_cents)}
              <span className="toggle-placeholder" />
            </div>
          </td>
          <td />
        </tr>
      </tfoot>
    </table>
  )
}

/** Monthly average of the categories marked as running costs (concept 7.3). */
export function RunningCostsReport() {
  const [months, setMonths] = useState(DEFAULT_MONTHS)
  const costs = useRunningCosts(months)
  const { navigate } = useNavigation()

  if (costs.isPending) {
    return <p>Lade laufende Kosten …</p>
  }
  if (costs.isError) {
    return <p role="alert">{costs.error.message}</p>
  }
  const { data } = costs
  const { period } = data

  if (period === null) {
    return (
      <section className="panel" aria-label="Laufende Kosten">
        <p>
          Noch kein vollständiger Monat vorhanden. Der erste und der letzte Monat mit Umsätzen werden
          nicht ausgewertet, weil sie unvollständig sein können. Es braucht also Umsätze aus
          mindestens drei Monaten.
        </p>
      </section>
    )
  }

  return (
    <>
      <div className="toolbar">
        <MonthsPicker months={data.months} available={data.available_months} onChange={setMonths} />
      </div>
      <p>
        Auswertungszeitraum: <strong>{rangeLabel(period.start, period.end)}</strong> (
        {plural(data.months, 'Monat', 'Monate')})
      </p>
      {data.first_booking_date !== null && data.last_booking_date !== null && (
        <p className="hint">
          Umsätze liegen vom {formatDate(data.first_booking_date)} bis zum{' '}
          {formatDate(data.last_booking_date)} vor. Der erste und der letzte Monat davon werden nicht
          ausgewertet, weil sie unvollständig sein können. Umsätze ohne Kategorie zählen nicht mit.
        </p>
      )}
      <section className="panel" aria-label="Laufende Kosten">
        <h2>
          Laufende Kosten pro Monat{' '}
          <span className="section-total">{formatCents(data.monthly_cents)}</span>
        </h2>
        {data.rows.length > 0 ? (
          <>
            <p className="hint">
              Mit ✎ ersetzt du einen berechneten Wert durch einen eigenen, Monats- und Jahreswert
              werden dabei gemeinsam angepasst. Eigene Werte bleiben gespeichert, auch wenn du den
              Zeitraum änderst, und haben keinen Einfluss auf die Umsätze. Bei einer Hauptkategorie
              ersetzen sie auch die Werte ihrer Unterkategorien.
            </p>
            <CostsTable data={data} period={period} />
          </>
        ) : data.has_categories ? (
          <p>Keine Umsätze in den ausgewählten Kategorien in diesem Zeitraum.</p>
        ) : (
          <>
            <p>
              Noch keine Kategorie ausgewählt. Lege im Reiter „Kategorien“ fest, welche Kategorien zu
              den laufenden Kosten zählen.
            </p>
            <button
              type="button"
              className="primary"
              onClick={() => {
                navigate({ view: 'rules', tab: 'categories' })
              }}
            >
              Kategorien auswählen
            </button>
          </>
        )}
      </section>
    </>
  )
}
