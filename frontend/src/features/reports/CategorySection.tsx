import { Fragment, useState } from 'react'
import type { Schemas } from '../../api/types'
import { formatCents, formatCount } from '../../components/format'
import type { ReportRow } from './api'
import { describeChange, formatShare } from './change'

export type Section = 'expense' | 'income' | 'transfer'

interface CategorySectionProps {
  title: string
  section: Section
  rows: readonly ReportRow[]
  totals: Schemas['SectionTotalsOut']
  /** Whether to compare with the previous period in addition to the previous year. */
  showPrevious: boolean
  onDrillDown: (row: ReportRow, section: Section) => void
}

const DEFAULT_COLORS: Record<Section, string> = {
  expense: 'var(--expense)',
  income: 'var(--income)',
  transfer: 'var(--muted)',
}

function ChangeCell({
  current,
  previous,
  section,
}: {
  current: number
  previous: number
  section: Section
}) {
  const change = describeChange(current, previous)
  // More spending is bad, more income is good; transfers are neutral.
  const tone =
    change.trend === null || section === 'transfer'
      ? ''
      : (change.trend === 'up') === (section === 'income')
        ? 'change--good'
        : 'change--bad'
  return <td className={`number change ${tone}`}>{change.text}</td>
}

function Row({
  row,
  level,
  maxAbs,
  section,
  showPrevious,
  expanded,
  onToggle,
  onDrillDown,
}: {
  row: ReportRow
  level: 0 | 1
  maxAbs: number
  section: Section
  showPrevious: boolean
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
      {showPrevious && (
        <ChangeCell current={row.total_cents} previous={row.previous_cents} section={section} />
      )}
      <ChangeCell current={row.total_cents} previous={row.previous_year_cents} section={section} />
    </tr>
  )
}

/** Without the previous period, rows that only have data there would be all zeros. */
function withData(rows: readonly ReportRow[], showPrevious: boolean): readonly ReportRow[] {
  return showPrevious
    ? rows
    : rows
        .filter((row) => row.count > 0 || row.previous_year_cents !== 0)
        .map((row) => ({ ...row, children: [...withData(row.children, false)] }))
}

/** Bars and table of one section (expenses, income or transfers), main categories expandable. */
export function CategorySection({
  title,
  section,
  rows: allRows,
  totals,
  showPrevious,
  onDrillDown,
}: CategorySectionProps) {
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(new Set())
  const rows = withData(allRows, showPrevious)
  const maxAbs = Math.max(0, ...rows.map((r) => Math.abs(r.total_cents)))
  const key = (row: ReportRow) => String(row.category_id ?? `none-${row.name}`)

  return (
    <section className="panel" aria-label={title}>
      <h2>
        {title} <span className="section-total">{formatCents(totals.current)}</span>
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
              {showPrevious && (
                <th scope="col" className="number">
                  Vorzeitraum
                </th>
              )}
              <th scope="col" className="number">
                Vorjahr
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
                    showPrevious={showPrevious}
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
                        showPrevious={showPrevious}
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
              <td className="number">{formatCents(totals.current)}</td>
              <td />
              <td />
              {showPrevious && (
                <ChangeCell current={totals.current} previous={totals.previous} section={section} />
              )}
              <ChangeCell
                current={totals.current}
                previous={totals.previous_year}
                section={section}
              />
            </tr>
          </tfoot>
        </table>
      )}
    </section>
  )
}
