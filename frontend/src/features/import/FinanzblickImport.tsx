import { useId, useState } from 'react'
import { useNavigation } from '../../app/navigation'
import { formatCount, formatDate, plural } from '../../components/format'
import { useCategories } from '../categories/api'
import { useDiscardPreview } from './api'
import { CategoryMappingTable } from './CategoryMappingTable'
import { ErrorMessage } from './ErrorMessage'
import { FileDropZone } from './FileDropZone'
import {
  useCommitFinanzblick,
  usePreviewFinanzblick,
  type FinanzblickCommit,
  type FinanzblickPreview,
  type FinanzblickResult,
} from './finanzblickApi'
import { currentChoice, sourceKey, toMapping, type Choice } from './mapping'

type Step =
  | { kind: 'select' }
  | { kind: 'preview'; file: File; preview: FinanzblickPreview }
  | { kind: 'done'; result: FinanzblickResult }

/** Import of a Finanzblick export: choose the account, map the categories, confirm. */
export function FinanzblickImport() {
  const [step, setStep] = useState<Step>({ kind: 'select' })
  // Kept across account changes, so decisions are not lost.
  const [choices, setChoices] = useState<ReadonlyMap<string, Choice>>(new Map())
  const previewImport = usePreviewFinanzblick()
  const commitImport = useCommitFinanzblick()
  const discardPreview = useDiscardPreview()

  function analyze(file: File, account: string | null) {
    commitImport.reset()
    previewImport.mutate(
      { file, account },
      {
        onSuccess: (preview) => {
          if (step.kind === 'preview') {
            discardPreview.mutate(step.preview.preview_id)
          }
          setStep({ kind: 'preview', file, preview })
        },
      },
    )
  }

  function reset() {
    previewImport.reset()
    commitImport.reset()
    setChoices(new Map())
    setStep({ kind: 'select' })
  }

  if (step.kind === 'done') {
    return <Result result={step.result} onAgain={reset} />
  }

  if (step.kind === 'select') {
    return (
      <section aria-label="Finanzblick-Export wählen" className="panel">
        <p>
          Wähle den CSV-Export aus Finanzblick. Die Kategorien darin kannst du vor dem Import
          zuordnen oder neu anlegen.
        </p>
        <FileDropZone
          single
          disabled={previewImport.isPending}
          onFiles={(files) => {
            analyze(files[0], null)
          }}
        />
        {previewImport.isPending && <p>Datei wird geprüft …</p>}
        {previewImport.isError && <ErrorMessage error={previewImport.error} />}
      </section>
    )
  }

  const { file, preview } = step
  return (
    <>
      <Preview
        preview={preview}
        choices={choices}
        busy={previewImport.isPending || commitImport.isPending}
        onChoice={(key, choice) => {
          setChoices((current) => new Map(current).set(key, choice))
        }}
        onAccount={(account) => {
          analyze(file, account)
        }}
        onCommit={(body) => {
          commitImport.mutate(
            { previewId: preview.preview_id, body },
            {
              onSuccess: (result) => {
                setStep({ kind: 'done', result })
              },
            },
          )
        }}
        onDiscard={() => {
          discardPreview.mutate(preview.preview_id)
          reset()
        }}
      />
      {previewImport.isError && <ErrorMessage error={previewImport.error} />}
      {commitImport.isError && <ErrorMessage error={commitImport.error} />}
    </>
  )
}

function Preview({
  preview,
  choices,
  busy,
  onChoice,
  onAccount,
  onCommit,
  onDiscard,
}: {
  preview: FinanzblickPreview
  choices: ReadonlyMap<string, Choice>
  busy: boolean
  onChoice: (key: string, choice: Choice) => void
  onAccount: (account: string) => void
  onCommit: (body: FinanzblickCommit) => void
  onDiscard: () => void
}) {
  const categories = useCategories()
  const accountId = useId()
  const nameId = useId()
  const [accountName, setAccountName] = useState('Girokonto')
  const [confirmed, setConfirmed] = useState(false)
  const [updateExisting, setUpdateExisting] = useState(true)
  const account = preview.selected_account
  const isFirstImport = preview.app_account_number === null
  const updatable = updateExisting && preview.other_source_count > 0
  const nothingToDo = preview.new_count === 0 && !updatable
  const blocked =
    !preview.can_commit ||
    categories.data === undefined ||
    (preview.needs_account_confirmation && !confirmed)

  return (
    <section aria-labelledby="finanzblick-heading" className="panel">
      <h2 id="finanzblick-heading">Vorschau</h2>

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

      {preview.accounts.length > 0 && (
        <div className="form-row">
          <label htmlFor={accountId}>Konto aus Finanzblick</label>
          <select
            id={accountId}
            value={account ?? ''}
            disabled={busy}
            onChange={(event) => {
              setConfirmed(false)
              onAccount(event.target.value)
            }}
          >
            {account === null && (
              <option value="" disabled>
                Bitte wählen
              </option>
            )}
            {preview.accounts.map((item) => (
              <option key={item.account} value={item.account}>
                {item.account} ({plural(item.row_count, 'Umsatz', 'Umsätze')})
              </option>
            ))}
          </select>
        </div>
      )}
      {preview.accounts.length > 1 && (
        <p className="hint">
          Die App führt ein Konto. Umsätze der anderen Konten werden nicht importiert.
        </p>
      )}

      {preview.needs_account_confirmation && (
        <div className="notice notice--warning">
          <p>
            Dieses Konto passt nicht zum Konto {preview.app_account_number} in der App.
          </p>
          <label className="checkbox">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(event) => {
                setConfirmed(event.target.checked)
              }}
            />
            Es ist dasselbe Konto, trotzdem importieren
          </label>
        </div>
      )}

      {account !== null && (
        <>
          <dl className="figures">
            <div>
              <dt>Neue Umsätze</dt>
              <dd>{formatCount(preview.new_count)}</dd>
            </div>
            <div>
              <dt>Bereits importiert</dt>
              <dd>{formatCount(preview.duplicate_count)}</dd>
            </div>
            <div>
              <dt>Schon aus Bank-Export da</dt>
              <dd>{formatCount(preview.other_source_count)}</dd>
            </div>
            <div>
              <dt>Fehlerhafte Zeilen</dt>
              <dd>{formatCount(preview.errors.length)}</dd>
            </div>
            <div>
              <dt>Zeitraum</dt>
              <dd>
                {preview.period_start === null || preview.period_end === null
                  ? '–'
                  : `${formatDate(preview.period_start)} bis ${formatDate(preview.period_end)}`}
              </dd>
            </div>
          </dl>

          {preview.errors.length > 0 && (
            <div className="notice notice--warning">
              <h3>Übersprungene Zeilen</h3>
              <ul>
                {preview.errors.map((error) => (
                  <li key={error.line_number}>
                    Zeile {error.line_number}: {error.message}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {preview.split_count > 0 && (
            <p className="notice notice--warning">
              {plural(preview.split_count, 'Zeile stammt', 'Zeilen stammen')} aus
              Splitbuchungen. Sie werden als einzelne Umsätze übernommen; prüfe sie nach dem
              Import.
            </p>
          )}

          {preview.other_source_count > 0 && (
            <label className="checkbox">
              <input
                type="checkbox"
                checked={updateExisting}
                onChange={(event) => {
                  setUpdateExisting(event.target.checked)
                }}
              />
              Kategorien auch auf die schon vorhandenen Umsätze übertragen (von Hand gesetzte
              bleiben)
            </label>
          )}

          {categories.data !== undefined && preview.categories.length > 0 && (
            <CategoryMappingTable
              sources={preview.categories}
              categories={categories.data}
              choices={choices}
              onChange={onChoice}
            />
          )}
        </>
      )}

      <form
        className="actions"
        onSubmit={(event) => {
          event.preventDefault()
          if (account === null) {
            return
          }
          onCommit({
            account,
            mappings: preview.categories.map((source) =>
              toMapping(
                source,
                currentChoice(source, choices.get(sourceKey(source)), categories.data ?? []),
              ),
            ),
            confirm_account: confirmed,
            account_name: isFirstImport ? accountName.trim() || null : null,
            update_existing: updateExisting,
          })
        }}
      >
        {isFirstImport && account !== null && (
          <label htmlFor={nameId}>
            Name des Kontos
            <input
              id={nameId}
              value={accountName}
              maxLength={100}
              onChange={(event) => {
                setAccountName(event.target.value)
              }}
            />
          </label>
        )}
        <button type="submit" className="primary" disabled={blocked || nothingToDo || busy}>
          {busy
            ? 'Bitte warten …'
            : nothingToDo && account !== null
              ? 'Keine neuen Umsätze'
              : preview.new_count === 0
                ? 'Kategorien übertragen'
                : `${plural(preview.new_count, 'Umsatz', 'Umsätze')} importieren`}
        </button>
        <button type="button" onClick={onDiscard} disabled={busy}>
          Verwerfen
        </button>
      </form>
    </section>
  )
}

function Result({ result, onAgain }: { result: FinanzblickResult; onAgain: () => void }) {
  const { navigate } = useNavigation()
  return (
    <section aria-labelledby="finanzblick-result" className="panel">
      <h2 id="finanzblick-result">Import abgeschlossen</h2>
      <p role="status">
        {plural(result.new_count, 'neuer Umsatz', 'neue Umsätze')} importiert,{' '}
        {plural(result.created_categories, 'Kategorie', 'Kategorien')} neu angelegt
        {result.updated_count > 0 &&
          `, ${plural(result.updated_count, 'vorhandener Umsatz', 'vorhandene Umsätze')} kategorisiert`}
        .
      </p>
      {result.uncategorized_count > 0 && (
        <p>
          {plural(result.uncategorized_count, 'Umsatz ist', 'Umsätze sind')} noch
          unkategorisiert.{' '}
          <button
            type="button"
            className="link"
            onClick={() => {
              navigate({ view: 'transactions', filter: { category: 'none' }, mode: 'groups' })
            }}
          >
            Jetzt kategorisieren
          </button>
        </p>
      )}
      <button type="button" onClick={onAgain}>
        Weitere Datei importieren
      </button>
    </section>
  )
}
