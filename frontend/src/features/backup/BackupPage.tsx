import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useId } from 'react'
import { apiDownload, apiGet, apiPostForm, apiPostJson } from '../../api/client'
import type { Schemas } from '../../api/types'
import { plural } from '../../components/format'

function useBackupInfo() {
  return useQuery({
    queryKey: ['backup'],
    queryFn: () => apiGet('/api/backup'),
    staleTime: Infinity,
  })
}

/** Resolves to the message for the user. */
function useCreateBackup() {
  return useMutation({
    mutationFn: async (download: boolean) => {
      if (download) {
        const name = await apiDownload('/api/backup/download', 'localledger-backup.sqlite')
        return `Download gestartet: ${name}`
      }
      const { path } = await apiPostJson<Schemas['BackupOut']>('/api/backup', {})
      return path === null
        ? 'Abgebrochen, es wurde nichts gespeichert.'
        : `Gespeichert unter ${path}`
    },
  })
}

function useRestoreBackup() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (file: File) => {
      const form = new FormData()
      form.append('file', file, file.name)
      return apiPostForm<Schemas['RestoreOut']>('/api/backup/restore', form)
    },
    // Everything may have changed.
    onSuccess: () => queryClient.invalidateQueries(),
  })
}

export function BackupPage() {
  const inputId = useId()
  const info = useBackupInfo()
  const create = useCreateBackup()
  const download = info.data?.download ?? false
  const createError = info.error ?? create.error
  const restore = useRestoreBackup()

  return (
    <div className="page">
      <h1>Sicherung</h1>

      <section className="panel" aria-labelledby={`${inputId}-create`}>
        <h2 id={`${inputId}-create`}>Sicherung erstellen</h2>
        <p>
          Speichert alle Daten (Umsätze, Kategorien, Regeln, Import-Historie) in einer Datei. Bewahre
          sie an einem sicheren Ort auf, z. B. auf einem externen Laufwerk.
        </p>
        <button
          type="button"
          className="primary"
          disabled={!info.isSuccess || create.isPending}
          onClick={() => {
            create.mutate(download)
          }}
        >
          {create.isPending
            ? 'Sichere …'
            : download
              ? 'Sicherung herunterladen'
              : 'Sicherung speichern …'}
        </button>
        {create.isSuccess && (
          <p role="status">{create.data}</p>
        )}
        {createError !== null && (
          <p role="alert" className="notice notice--error">
            {createError.message}
          </p>
        )}
      </section>

      <section className="panel" aria-labelledby={`${inputId}-restore`}>
        <h2 id={`${inputId}-restore`}>Sicherung wiederherstellen</h2>
        <p>
          Ersetzt <strong>alle aktuellen Daten</strong> durch die Sicherung. Vorher legt die App
          automatisch eine Kopie der aktuellen Daten an.
        </p>
        <label htmlFor={inputId} className="button">
          Sicherungsdatei wählen …
        </label>
        <input
          id={inputId}
          className="visually-hidden"
          type="file"
          accept=".sqlite,.db,application/vnd.sqlite3,application/x-sqlite3"
          disabled={restore.isPending}
          onChange={(event) => {
            const file = Array.from(event.target.files ?? []).at(0) ?? null
            event.target.value = ''
            if (
              file !== null &&
              window.confirm(
                `Alle aktuellen Daten durch „${file.name}“ ersetzen? Eine Kopie der aktuellen Daten wird vorher gespeichert.`,
              )
            ) {
              restore.mutate(file)
            }
          }}
        />
        {restore.isPending && <p>Stelle wieder her …</p>}
        {restore.isSuccess && (
          <div role="status" className="notice">
            <p>
              Wiederhergestellt: {plural(restore.data.transaction_count, 'Umsatz', 'Umsätze')}.
            </p>
            <p className="note">Die vorherigen Daten liegen unter {restore.data.safety_copy}</p>
          </div>
        )}
        {restore.isError && (
          <p role="alert" className="notice notice--error">
            {restore.error.message}
          </p>
        )}
      </section>
    </div>
  )
}
