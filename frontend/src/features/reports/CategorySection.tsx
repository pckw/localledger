import { Fragment, useState } from 'react'
import { formatCents, formatCount } from '../../components/format'
import type { ReportRow } from './api'
import { formatShare } from './share'

export type Section = 'expense' | 'income' | 'transfer'

interface CategorySectionProps {
  title: string
  section: Section
  rows: readonly ReportRow[]
  totalCents: number
  onDrillDown: (row: ReportRow, section: Section) => void
}

const DEFAULT_COLORS: Record<Section, string> = {
  expense: 'var(--expense)',
  income: 'var(--income)',
  transfer: 'var(--muted)',
}

function Row({
  row,
  level,
  maxAbs,
  section,
  expanded,
  onToggle,
  onDrillDown,
}: {
  row: ReportRow
  level: 0 | 1
  maxAbs: number
  section: Section
  expanded: boolean
  onToggle: (() => void) | null
  onDrillDown: (row: ReportRow, section: Section) => void
}) {
  const width = maxAbs === 0 ? 0 : (Math.abs(row.total_cents) / maxAbs) * 100
  return (
    <tr className={level === 1 ? 'report-row report-row--child' : 'report-row'}>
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
          <button
            type="button"
            className="link"
            title="Umsätze anzeigen"
            onClick={() => {
              onDrillDown(row, section)
            }}
          >
            {row.name}
          </button>
        </span>
      </th>
      <td className="bar-cell" aria-hidden="true">
        <span
          className="bar"
          style={{
            width: `${String(width)}%`,
            background: row.color ?? DEFAULT_COLORS[section],
          }}
        />
      </td>
      <td className="number">{formatCents(row.total_cents)}</td>
      <td className="number">{formatCount(row.count)}</td>
      <td className="number">{formatShare(row.share)}</td>
    </tr>
  )
}

/** Bars and table of one section (expenses, income or transfers), main categories expandable. */
export function CategorySection({
  title,
  section,
  rows,
  totalCents,
  onDrillDown,
}: CategorySectionProps) {
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(new Set())
  const maxAbs = Math.max(0, ...rows.map((r) => Math.abs(r.total_cents)))
  const key = (row: ReportRow) => String(row.category_id ?? `none-${row.name}`)

  return (
    <section className="panel" aria-label={title}>
      <h2>
        {title} <span className="section-total">{formatCents(totalCents)}</span>
      </h2>
      {rows.length === 0 ? (
        <p>Keine Umsätze in diesem Zeitraum.</p>
      ) : (
        <table className="report">
          <thead>
            <tr>
              <th scope="col">Kategorie</th>
              <th scope="col" className="bar-cell">
                <span className="visually-hidden">Anteil als Balken</span>
              </th>
              <th scope="col" className="number">
                Summe
              </th>
              <th scope="col" className="number">
                Anzahl
              </th>
              <th scope="col" className="number">
                Anteil
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const isOpen = expanded.has(key(row))
              return (
                <Fragment key={key(row)}>
                  <Row
                    row={row}
                    level={0}
                    maxAbs={maxAbs}
                    section={section}
                    expanded={isOpen}
                    onToggle={
                      row.children.length === 0
                        ? null
                        : () => {
                            const next = new Set(expanded)
                            if (isOpen) {
                              next.delete(key(row))
                            } else {
                              next.add(key(row))
                            }
                            setExpanded(next)
                          }
                    }
                    onDrillDown={onDrillDown}
                  />
                  {isOpen &&
                    row.children.map((child) => (
                      <Row
                        key={key(child)}
                        row={child}
                        level={1}
                        maxAbs={maxAbs}
                        section={section}
                        expanded={false}
                        onToggle={null}
                        onDrillDown={onDrillDown}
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
              <td className="number">{formatCents(totalCents)}</td>
              <td />
              <td />
            </tr>
          </tfoot>
        </table>
      )}
    </section>
  )
}
