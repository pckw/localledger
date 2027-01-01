import { periodContaining, periodLabel, shiftPeriod, type PeriodKind, type ReportPeriod } from './period'

const KINDS: [PeriodKind, string][] = [
  ['month', 'Monat'],
  ['quarter', 'Quartal'],
  ['year', 'Jahr'],
  ['custom', 'Frei'],
]

interface PeriodPickerProps {
  period: ReportPeriod
  onChange: (period: ReportPeriod) => void
}

export function PeriodPicker({ period, onChange }: PeriodPickerProps) {
  return (
    <div className="period-picker">
      <div className="segmented" role="group" aria-label="Zeitraum-Art">
        {KINDS.map(([kind, label]) => (
          <button
            key={kind}
            type="button"
            aria-pressed={period.kind === kind}
            onClick={() => {
              onChange(
                kind === 'custom'
                  ? { ...period, kind }
                  : periodContaining(kind, period.kind === 'custom' ? period.to : period.from),
              )
            }}
          >
            {label}
          </button>
        ))}
      </div>
      <div className="period-picker__nav">
        <button
          type="button"
          aria-label="Vorheriger Zeitraum"
          onClick={() => {
            onChange(shiftPeriod(period, -1))
          }}
        >
          ‹
        </button>
        {period.kind === 'custom' ? (
          <span className="period-picker__custom">
            <input
              type="date"
              aria-label="Von"
              value={period.from}
              max={period.to}
              onChange={(event) => {
                if (event.target.value) {
                  onChange({ ...period, from: event.target.value })
                }
              }}
            />
            bis
            <input
              type="date"
              aria-label="Bis"
              value={period.to}
              min={period.from}
              onChange={(event) => {
                if (event.target.value) {
                  onChange({ ...period, to: event.target.value })
                }
              }}
            />
          </span>
        ) : (
          <strong className="period-picker__label" aria-live="polite">
            {periodLabel(period)}
          </strong>
        )}
        <button
          type="button"
          aria-label="Nächster Zeitraum"
          onClick={() => {
            onChange(shiftPeriod(period, 1))
          }}
        >
          ›
        </button>
      </div>
    </div>
  )
}
