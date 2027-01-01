import { useState } from 'react'
import { useNavigation } from '../../app/navigation'
import { plural } from '../../components/format'
import {
  useCommitImport,
  useDiscardPreview,
  usePreviewImport,
  type ImportPreview,
  type ImportResult,
} from './api'
import { ErrorMessage } from './ErrorMessage'
import { FileDropZone } from './FileDropZone'
import { FinanzblickImport } from './FinanzblickImport'
import { ImportHistory } from './ImportHistory'
import { PreviewPanel } from './PreviewPanel'

type Step =
  | { kind: 'select' }
  | { kind: 'preview'; preview: ImportPreview }
  | { kind: 'done'; result: ImportResult }

type Source = 'bank' | 'finanzblick'

const SOURCES: [Source, string][] = [
  ['bank', 'Bank-Export'],
  ['finanzblick', 'Finanzblick'],
]

export function ImportPage() {
  const [step, setStep] = useState<Step>({ kind: 'select' })
  const previewImport = usePreviewImport()
  const commitImport = useCommitImport()
  const discardPreview = useDiscardPreview()
  const { navigate } = useNavigation()
  const [source, setSource] = useState<Source>('bank')
  // Like the bank import, the Finanzblick import keeps its state while hidden.
  const [finanzblickOpened, setFinanzblickOpened] = useState(false)

  function selectFiles(files: File[]) {
    commitImport.reset()
    previewImport.mutate(files, {
      onSuccess: (preview) => {
        setStep({ kind: 'preview', preview })
      },
    })
  }

  function commit(preview: ImportPreview, accountName: string | null) {
    commitImport.mutate(
      { previewId: preview.preview_id, accountName },
      {
        onSuccess: (result) => {
          setStep({ kind: 'done', result })
        },
      },
    )
  }

  function discard(preview: ImportPreview) {
    // Frees the uploaded files in the backend; the UI does not wait for it.
    discardPreview.mutate(preview.preview_id)
    commitImport.reset()
    setStep({ kind: 'select' })
  }

  return (
    <div className="page">
      <h1>Import</h1>
      <div className="segmented tabs" role="group" aria-label="Quelle">
        {SOURCES.map(([id, label]) => (
          <button
            key={id}
            type="button"
            aria-pressed={source === id}
            onClick={() => {
              setSource(id)
              if (id === 'finanzblick') {
                setFinanzblickOpened(true)
              }
            }}
          >
            {label}
          </button>
        ))}
      </div>

      {finanzblickOpened && (
        <div hidden={source !== 'finanzblick'}>
          <FinanzblickImport />
        </div>
      )}

      {source === 'bank' && step.kind === 'select' && (
        <section aria-label="Dateien wählen" className="panel">
          <FileDropZone disabled={previewImport.isPending} onFiles={selectFiles} />
          {previewImport.isPending && <p>Dateien werden geprüft …</p>}
          {previewImport.isError && <ErrorMessage error={previewImport.error} />}
        </section>
      )}

      {source === 'bank' && step.kind === 'preview' && (
        <>
          <PreviewPanel
            // A new preview starts with a fresh form.
            key={step.preview.preview_id}
            preview={step.preview}
            committing={commitImport.isPending}
            onCommit={(accountName) => {
              commit(step.preview, accountName)
            }}
            onDiscard={() => {
              discard(step.preview)
            }}
          />
          {commitImport.isError && <ErrorMessage error={commitImport.error} />}
        </>
      )}

      {source === 'bank' && step.kind === 'done' && (
        <section aria-labelledby="result-heading" className="panel">
          <h2 id="result-heading">Import abgeschlossen</h2>
          <p role="status">
            {plural(step.result.new_count, 'neuer Umsatz', 'neue Umsätze')} importiert.
          </p>
          {step.result.uncategorized_count > 0 ? (
            <p>
              {plural(step.result.uncategorized_count, 'Umsatz ist', 'Umsätze sind')} noch
              unkategorisiert.{' '}
              <button
                type="button"
                className="link"
                onClick={() => {
                  navigate({
                    view: 'transactions',
                    filter: { category: 'none' },
                    mode: 'groups',
                  })
                }}
              >
                Jetzt kategorisieren
              </button>
            </p>
          ) : (
            <p>Alle neuen Umsätze sind kategorisiert.</p>
          )}
          <button
            type="button"
            onClick={() => {
              commitImport.reset()
              setStep({ kind: 'select' })
            }}
          >
            Weitere Dateien importieren
          </button>
        </section>
      )}

      <ImportHistory />
    </div>
  )
}
