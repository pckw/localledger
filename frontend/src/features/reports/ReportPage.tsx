import { useState } from 'react'
import { useNavigation } from '../../app/navigation'
import { formatCents } from '../../components/format'
import type { TransactionFilter } from '../transactions/filter'
import { useCategoryReport, useNewestBookingDate, type ReportRow } from './api'
import { describeChange } from './change'
import { CategorySection, type Section } from './CategorySection'
import { PeriodPicker } from './PeriodPicker'
import { periodContaining, rangeLabel, yearToDate, type ReportPeriod } from './period'
import { RunningCostsReport } from './RunningCostsReport'
import { TimelineSection } from './TimelineSection'

function today(): string {
  const now = new Date()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${String(now.getFullYear())}-${month}-${day}`
}

function Figure({
  label,
  cents,
  comparison,
  previousCents,
  className = '',
}: {
  label: string
  cents: number
  comparison: string
  previousCents: number
  className?: string
}) {
  return (
    <div>
      <dt>{label}</dt>
      <dd className={className}>{formatCents(cents)}</dd>
      <dd className="note">{comparison}: {describeChange(cents, previousCents).text}</dd>
    </div>
  )
}

const VIEWS: [boolean, string][] = [
  [false, 'Zeitraum'],
  [true, 'Kumuliert'],
]

function Report({ initialPeriod }: { initialPeriod: ReportPeriod }) {
  const [period, setPeriod] = useState(initialPeriod)
  const [includeTransfers, setIncludeTransfers] = useState(false)
  const [cumulative, setCumulative] = useState(false)
  const range = cumulative ? yearToDate(period) : period
  const report = useCategoryReport(range.from, range.to, includeTransfers)
  // Running totals are compared with the same months of the previous year; the
  // days just before January 1st would not be a meaningful comparison.
  const comparison = cumulative ? 'Vorjahr' : 'Vorzeitraum'
  const compared = cumulative ? 'previous_year' : 'previous'
  const { navigate } = useNavigation()

  function drillDown(row: ReportRow, section: Section) {
    const filter: TransactionFilter = { from: range.from, to: range.to }
    if (row.category_id === null) {
      // Uncategorized rows are split by sign (expense or income section).
      filter.category = 'none'
      filter.direction = section === 'income' ? 'income' : 'expense'
    } else {
      filter.category = row.category_id
    }
    navigate({ view: 'transactions', filter, mode: 'list' })
  }

  return (
    <>
      <div className="toolbar">
        <PeriodPicker period={period} onChange={setPeriod} />
        <div className="segmented" role="group" aria-label="Ansicht">
          {VIEWS.map(([value, label]) => (
            <button
              key={label}
              type="button"
              aria-pressed={cumulative === value}
              onClick={() => {
                setCumulative(value)
              }}
            >
              {label}
            </button>
          ))}
        </div>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={includeTransfers}
            onChange={(event) => {
              setIncludeTransfers(event.target.checked)
            }}
          />
          Umbuchungen einbeziehen
        </label>
      </div>

      {report.isPending && <p>Lade Auswertung …</p>}
      {report.isError && <p role="alert">{report.error.message}</p>}
      {report.isSuccess && (
        <>
          <p className="hint">
            {cumulative ? (
              <>
                Aufsummiert seit Jahresbeginn:{' '}
                {rangeLabel(report.data.period.start, report.data.period.end)}. Vergleich mit{' '}
              </>
            ) : (
              <>
                Vergleich mit{' '}
                {rangeLabel(report.data.previous_period.start, report.data.previous_period.end)}{' '}
                (Vorzeitraum) und{' '}
              </>
            )}
            {rangeLabel(report.data.previous_year_period.start, report.data.previous_year_period.end)}{' '}
            (Vorjahr).
          </p>
          <dl className="figures panel">
            <Figure
              label="Einnahmen"
              cents={report.data.income_cents}
              comparison={comparison}
              previousCents={report.data.income_totals[compared]}
              className="income"
            />
            <Figure
              label="Ausgaben"
              cents={report.data.expense_cents}
              comparison={comparison}
              previousCents={report.data.expense_totals[compared]}
              className="expense"
            />
            <div>
              <dt>Saldo</dt>
              <dd className={report.data.balance_cents < 0 ? 'expense' : 'income'}>
                {formatCents(report.data.balance_cents)}
              </dd>
              <dd className="note">
                {comparison}:{' '}
                {formatCents(
                  report.data.income_totals[compared] +
                    report.data.expense_totals[compared] +
                    (report.data.include_transfers ? report.data.transfer_totals[compared] : 0),
                )}
              </dd>
            </div>
          </dl>
        </>
      )}
      {/* Independent of the report's state, so that zoom and selection survive a failed request. */}
      <TimelineSection
        period={period}
        cumulative={cumulative}
        includeTransfers={includeTransfers}
        onSelectPeriod={setPeriod}
      />
      {report.isSuccess && (
        <>
          <CategorySection
            title="Ausgaben"
            section="expense"
            rows={report.data.expenses}
            totals={report.data.expense_totals}
            showPrevious={!cumulative}
            onDrillDown={drillDown}
          />
          <CategorySection
            title="Einnahmen"
            section="income"
            rows={report.data.income}
            totals={report.data.income_totals}
            showPrevious={!cumulative}
            onDrillDown={drillDown}
          />
          {report.data.include_transfers && (
            <CategorySection
              title="Umbuchungen"
              section="transfer"
              rows={report.data.transfers}
              totals={report.data.transfer_totals}
              showPrevious={!cumulative}
              onDrillDown={drillDown}
            />
          )}
        </>
      )}
    </>
  )
}

type Tab = 'overview' | 'running-costs'

const TABS: [Tab, string][] = [
  ['overview', 'Übersicht'],
  ['running-costs', 'Laufende Kosten'],
]

/** The report opens on the month of the newest transaction. */
export function ReportPage() {
  const [tab, setTab] = useState<Tab>('overview')
  const newest = useNewestBookingDate()
  if (newest.isPending) {
    return <p>Lade …</p>
  }
  if (newest.isSuccess && newest.data === null) {
    return <EmptyState />
  }
  const anchor = newest.data ?? today()
  return (
    <div className="page page--wide">
      <h1>Auswertung</h1>
      <div className="segmented tabs" role="group" aria-label="Bereich">
        {TABS.map(([id, label]) => (
          <button
            key={id}
            type="button"
            aria-pressed={tab === id}
            onClick={() => {
              setTab(id)
            }}
          >
            {label}
          </button>
        ))}
      </div>
      {/* Only hidden, so that period, selection and zoom survive a look at the other tab. */}
      <div hidden={tab !== 'overview'}>
        <Report initialPeriod={periodContaining('month', anchor)} />
      </div>
      {tab === 'running-costs' && <RunningCostsReport />}
    </div>
  )
}

function EmptyState() {
  const { navigate } = useNavigation()
  return (
    <div className="page">
      <h1>Auswertung</h1>
      <section className="panel">
        <p>Noch keine Umsätze vorhanden. Importiere zuerst die CSV-Exporte deiner Bank.</p>
        <button
          type="button"
          className="primary"
          onClick={() => {
            navigate({ view: 'import' })
          }}
        >
          Zum Import
        </button>
      </section>
    </div>
  )
}
