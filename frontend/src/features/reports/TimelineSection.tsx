import { useCallback, useMemo, useState } from 'react'
import { EChart } from '../../components/EChart'
import { formatCents } from '../../components/format'
import { useThemeColors } from '../../components/useThemeColors'
import { useCategories } from '../categories/api'
import { useMonthlyReport } from './api'
import { toggleCategory, type HiddenCategories } from './categorySelection'
import { followPeriod, periodContaining, timelineRange, type ReportPeriod } from './period'
import { isShown, monthKey, monthName, timelineOption, timelineSeries, type TimelineMode } from './timeline'

const MODES: [TimelineMode, string][] = [
  ['totals', 'Einnahmen & Ausgaben'],
  ['expenses', 'Ausgaben nach Kategorie'],
  ['income', 'Einnahmen nach Kategorie'],
]

const NONE_HIDDEN: HiddenCategories = new Set()

/**
 * Amounts per month over time, or their running totals per calendar year;
 * a click on a month selects it for the report. If only one main category is
 * selected, its subcategories are shown.
 */
export function TimelineSection({
  period,
  cumulative,
  includeTransfers,
  onSelectPeriod,
}: {
  period: ReportPeriod
  cumulative: boolean
  includeTransfers: boolean
  onSelectPeriod: (period: ReportPeriod) => void
}) {
  const [mode, setMode] = useState<TimelineMode>('totals')
  const [hiddenByMode, setHiddenByMode] = useState<Partial<Record<TimelineMode, HiddenCategories>>>(
    {},
  )
  const [shown, setShown] = useState(() => timelineRange(period))
  const range = followPeriod(shown, period)
  if (range.from !== shown.from || range.to !== shown.to) {
    setShown(range)
  }
  const report = useMonthlyReport(range.from, range.to, includeTransfers)
  const categories = useCategories()
  const colors = useThemeColors()

  const data = report.data
  const rows = useMemo(() => data?.rows.filter((row) => isShown(row, data.from)), [data])
  // Once shown, the chart stays mounted: it keeps its zoom while data is missing after an error.
  const [chartShown, setChartShown] = useState(false)
  if (rows !== undefined && !chartShown) {
    setChartShown(true)
  }
  const byCategory = mode !== 'totals'
  const hidden = hiddenByMode[mode] ?? NONE_HIDDEN
  // `mainSeries` are all series that can be selected, `series` the ones shown.
  const { mainSeries, series, splitName } = useMemo(() => {
    const build = (mainCategory?: number) =>
      timelineSeries(mode, data?.rows ?? [], categories.data ?? [], colors, includeTransfers, {
        cumulative,
        firstShown: data?.rows.filter((row) => !isShown(row, data.from)).length,
        mainCategory,
      })
    const mainSeries = build()
    if (!byCategory) {
      return { mainSeries, series: mainSeries, splitName: null }
    }
    const selected = mainSeries.filter((item) => !hidden.has(item.categoryId ?? null))
    const only = selected.length === 1 ? selected[0].categoryId : null
    if (typeof only === 'number') {
      const parts = build(only)
      if (parts.some((item) => item.categoryId !== only)) {
        return { mainSeries, series: parts, splitName: selected[0].name }
      }
    }
    return { mainSeries, series: selected, splitName: null }
  }, [mode, byCategory, hidden, data, categories.data, colors, includeTransfers, cumulative])
  const option = useMemo(
    // Main categories are selected with the buttons above the chart instead of a legend.
    () => timelineOption(series, rows ?? [], period, colors, !byCategory || splitName !== null),
    [series, rows, period, colors, byCategory, splitName],
  )
  const allIds = [null, ...(categories.data ?? []).map((category) => category.id)]
  const setHidden = (next: HiddenCategories) => {
    setHiddenByMode((previous) => ({ ...previous, [mode]: next }))
  }
  const selectIndex = useCallback(
    (index: number) => {
      const row = rows?.at(index)
      if (row !== undefined) {
        onSelectPeriod(periodContaining('month', `${monthKey(row.year, row.month)}-01`))
      }
    },
    [rows, onSelectPeriod],
  )

  const modeLabel = MODES.find(([id]) => id === mode)?.[1] ?? ''
  // The chart keeps one zoom per label; amounts of a single category need their own.
  const chartLabel =
    modeLabel + (splitName === null ? '' : `: ${splitName}`) + (cumulative ? ' (kumuliert)' : '')

  return (
    <section className="panel" aria-labelledby="timeline-title">
      <div className="toolbar">
        <h2 id="timeline-title">Zeitverlauf</h2>
        <div className="segmented" role="group" aria-label="Darstellung">
          {MODES.map(([id, label]) => (
            <button
              key={id}
              type="button"
              aria-pressed={mode === id}
              onClick={() => {
                setMode(id)
              }}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      {report.isError && <p role="alert">{report.error.message}</p>}
      {byCategory && mainSeries.length > 0 && (
        <div className="category-chips" role="group" aria-label="Kategorien im Zeitverlauf">
          <button
            type="button"
            disabled={mainSeries.every((item) => !hidden.has(item.categoryId ?? null))}
            onClick={() => {
              setHidden(NONE_HIDDEN)
            }}
          >
            Alle auswählen
          </button>
          <button
            type="button"
            disabled={mainSeries.every((item) => hidden.has(item.categoryId ?? null))}
            onClick={() => {
              setHidden(new Set(allIds))
            }}
          >
            Alle abwählen
          </button>
          {mainSeries.map((item) => {
            const id = item.categoryId ?? null
            return (
              <button
                key={id ?? 'none'}
                type="button"
                className="category-chip"
                aria-pressed={!hidden.has(id)}
                onClick={() => {
                  const available = mainSeries.map((other) => other.categoryId ?? null)
                  setHidden(toggleCategory(hidden, id, available, allIds))
                }}
              >
                <span className="category-chip__color" style={{ background: item.color }} />
                {item.name}
              </button>
            )
          })}
        </div>
      )}
      {byCategory && rows !== undefined && series.length === 0 && (
        <p className="hint">
          {mainSeries.length === 0
            ? 'Keine Umsätze in diesen Monaten.'
            : 'Keine der Kategorien mit Umsätzen in diesen Monaten ist ausgewählt.'}
        </p>
      )}
      {chartShown && (
        <EChart
          option={option}
          label={chartLabel}
          onSelectIndex={selectIndex}
        />
      )}
      {rows !== undefined && (
        <>
          <p className="hint">
            {cumulative && 'Die Beträge sind ab Januar aufsummiert und beginnen jedes Jahr neu. '}
            Ein Klick auf einen Monat wählt ihn für die Auswertung aus. Das Mausrad auf der y-Achse
            zoomt, Ziehen verschiebt den Ausschnitt, ein Doppelklick setzt ihn zurück.
            {byCategory &&
              ' Ist nur eine Kategorie ausgewählt, werden ihre Unterkategorien angezeigt.'}
          </p>
          <details>
            <summary>Werte als Tabelle</summary>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Monat</th>
                    {series.map((item) => (
                      <th key={item.name} scope="col" className="number">
                        {item.name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row, index) => (
                    <tr key={monthKey(row.year, row.month)}>
                      <th scope="row">
                        <button
                          type="button"
                          className="link"
                          onClick={() => {
                            selectIndex(index)
                          }}
                        >
                          {monthName(row)}
                        </button>
                      </th>
                      {series.map((item) => (
                        <td key={item.name} className="number">
                          {formatCents(item.values[index])}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      )}
    </section>
  )
}
