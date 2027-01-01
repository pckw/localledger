import { useId, useState } from 'react'
import { formatCents, formatCount, formatDate, formatMonth, plural } from '../../components/format'
import type { FilePreview, ImportPreview } from './api'

interface PreviewPanelProps {
  preview: ImportPreview
  committing: boolean
  onCommit: (accountName: string | null) => void
  onDiscard: () => void
}

const DEFAULT_ACCOUNT_NAME = 'Girokonto'

function period(start: string | null, end: string | null): string {
  if (start === null || end === null) {
    return '–'
  }
  return `${formatDate(start)} bis ${formatDate(end)}`
}

function fileNotes(file: FilePreview): string[] {
  const notes: string[] = []
  if (file.fatal_error !== null) {
    notes.push(file.fatal_error)
  }
  if (file.already_imported) {
    notes.push('Diese Datei wurde bereits importiert.')
  }
  if (file.duplicate_in_run) {
    notes.push('Diese Datei ist doppelt ausgewählt.')
  }
  return notes
}

function FileTable({ files }: { files: FilePreview[] }) {
  return (
    <table>
      <caption>Dateien</caption>
      <thead>
        <tr>
          <th scope="col">Datei</th>
          <th scope="col">Zeitraum</th>
          <th scope="col" className="number">
            Neu
          </th>
          <th scope="col" className="number">
            Duplikate
          </th>
          <th scope="col" className="number">
            Vorgemerkt
          </th>
          <th scope="col" className="number">
            Fehler
          </th>
          <th scope="col" className="number">
            Saldo laut Export
          </th>
        </tr>
      </thead>
      <tbody>
        {files.map((file, index) => {
          const notes = fileNotes(file)
          return (
            <tr key={`${file.file_sha256}-${String(index)}`}>
              <td>
                {file.file_name}
                {notes.map((note) => (
                  <div key={note} className="note">
                    {note}
                  </div>
                ))}
              </td>
              <td>{period(file.period_start, file.period_end)}</td>
              <td className="number">{formatCount(file.new_count)}</td>
              <td className="number">{formatCount(file.duplicate_count)}</td>
              <td className="number">{formatCount(file.pending_skipped)}</td>
              <td className="number">{formatCount(file.errors.length)}</td>
              <td className="number">
                {file.balance_cents === null ? '–' : formatCents(file.balance_cents)}
                {file.balance_date !== null && (
                  <div className="note">am {formatDate(file.balance_date)}</div>
                )}
              </td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

function RowErrors({ files }: { files: FilePreview[] }) {
  const withErrors = files.filter((file) => file.errors.length > 0)
  if (withErrors.length === 0) {
    return null
  }
  return (
    <section className="notice notice--warning">
      <h3>Übersprungene Zeilen</h3>
      <p>Diese Zeilen konnten nicht gelesen werden und werden nicht importiert.</p>
      {withErrors.map((file) => (
        <div key={file.file_sha256}>
          <h4>{file.file_name}</h4>
          <ul>
            {file.errors.map((error) => (
              <li key={error.line_number}>
                Zeile {error.line_number}: {error.message}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  )
}

function PossibleDuplicates({ preview }: { preview: ImportPreview }) {
  if (preview.possible_duplicates.length === 0) {
    return null
  }
  return (
    <section className="notice notice--warning">
      <h3>Mögliche Duplikate</h3>
      <p>
        Diese neuen Umsätze ähneln bereits vorhandenen (gleicher Betrag und gleiche Gegenpartei,
        aber anderer Text). Sie werden trotzdem importiert. Prüfe sie danach in der
        Umsatzliste.
      </p>
      <table>
        <thead>
          <tr>
            <th scope="col">Datum</th>
            <th scope="col">Gegenpartei</th>
            <th scope="col" className="number">
              Betrag
            </th>
            <th scope="col">Vorhandener Umsatz</th>
            <th scope="col">Datei</th>
          </tr>
        </thead>
        <tbody>
          {preview.possible_duplicates.map((duplicate) => (
            <tr key={`${duplicate.file_name}-${String(duplicate.line_number)}`}>
              <td>{formatDate(duplicate.booking_date)}</td>
              <td>{duplicate.counterparty ?? '–'}</td>
              <td className="number">{formatCents(duplicate.amount_cents)}</td>
              <td>
                {formatDate(duplicate.existing_booking_date)}: {duplicate.existing_purpose}
              </td>
              <td>
                {duplicate.file_name}, Zeile {duplicate.line_number}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

/** Summary of a preview with confirm and discard. */
export function PreviewPanel({ preview, committing, onCommit, onDiscard }: PreviewPanelProps) {
  const accountNameId = useId()
  const [accountName, setAccountName] = useState(DEFAULT_ACCOUNT_NAME)
  const isFirstImport = !preview.account_exists
  const trimmedName = accountName.trim()
  const nothingNew = preview.new_count === 0
  const otherSourceCount = preview.files.reduce((sum, file) => sum + file.other_source_count, 0)

  return (
    <section aria-labelledby="preview-heading" className="panel">
      <h2 id="preview-heading">Vorschau</h2>

      {preview.problems.length > 0 && (
        <div role="alert" className="notice notice--error">
          <h3>Import nicht möglich</h3>
          <ul>
            {preview.problems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        </div>
      )}

      <dl className="figures">
        <div>
          <dt>Neue Umsätze</dt>
          <dd>{formatCount(preview.new_count)}</dd>
        </div>
        <div>
          <dt>Bereits vorhanden</dt>
          <dd>{formatCount(preview.duplicate_count)}</dd>
        </div>
        {otherSourceCount > 0 && (
          <div>
            <dt>Schon aus Finanzblick da</dt>
            <dd>{formatCount(otherSourceCount)}</dd>
          </div>
        )}
        <div>
          <dt>Vorgemerkt (übersprungen)</dt>
          <dd>{formatCount(preview.pending_skipped)}</dd>
        </div>
        <div>
          <dt>Fehlerhafte Zeilen</dt>
          <dd>{formatCount(preview.error_count)}</dd>
        </div>
        <div>
          <dt>Zeitraum</dt>
          <dd>{period(preview.period_start, preview.period_end)}</dd>
        </div>
        <div>
          <dt>Konto</dt>
          <dd>
            {preview.account_number ?? '–'}
            {preview.account_number !== null && isFirstImport && ' (neu)'}
          </dd>
        </div>
      </dl>

      {preview.gaps.length > 0 && (
        <div className="notice notice--warning">
          <h3>Lücken im Zeitraum</h3>
          <p>
            In {plural(preview.gaps.length, 'Monat', 'Monaten')} gibt es keine Umsätze. Fehlt
            dafür ein Export?
          </p>
          <p>{preview.gaps.map((gap) => formatMonth(gap.year, gap.month)).join(', ')}</p>
        </div>
      )}

      <FileTable files={preview.files} />
      <RowErrors files={preview.files} />
      <PossibleDuplicates preview={preview} />

      <form
        className="actions"
        onSubmit={(event) => {
          event.preventDefault()
          onCommit(isFirstImport ? trimmedName || null : null)
        }}
      >
        {isFirstImport && preview.can_commit && !nothingNew && (
          <label htmlFor={accountNameId}>
            Name des Kontos
            <input
              id={accountNameId}
              value={accountName}
              maxLength={100}
              onChange={(event) => {
                setAccountName(event.target.value)
              }}
            />
          </label>
        )}
        <button
          type="submit"
          className="primary"
          // Nothing new (e.g. the same export again): no batch for the history either.
          disabled={!preview.can_commit || nothingNew || committing}
        >
          {committing
            ? 'Importiere …'
            : nothingNew
              ? 'Keine neuen Umsätze'
              : `${plural(preview.new_count, 'Umsatz', 'Umsätze')} importieren`}
        </button>
        <button type="button" onClick={onDiscard} disabled={committing}>
          Verwerfen
        </button>
      </form>
    </section>
  )
}
