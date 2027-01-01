import { formatCents, formatCount, formatDate, formatDateTime } from '../../components/format'
import { useImportHistory } from './api'

export function ImportHistory() {
  const history = useImportHistory()

  return (
    <section aria-labelledby="history-heading" className="panel">
      <h2 id="history-heading">Bisherige Importe</h2>
      {history.isPending && <p>Lade …</p>}
      {history.isError && <p role="alert">{history.error.message}</p>}
      {history.isSuccess && history.data.length === 0 && <p>Noch keine Dateien importiert.</p>}
      {history.isSuccess && history.data.length > 0 && (
        <table>
          <thead>
            <tr>
              <th scope="col">Importiert am</th>
              <th scope="col">Datei</th>
              <th scope="col">Exportiert am</th>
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
                Saldo laut Export
              </th>
            </tr>
          </thead>
          <tbody>
            {history.data.map((batch) => (
              <tr key={batch.id}>
                <td>{formatDateTime(batch.imported_at, { utc: true })}</td>
                <td>{batch.file_name}</td>
                <td>{batch.exported_at === null ? '–' : formatDateTime(batch.exported_at)}</td>
                <td className="number">{formatCount(batch.rows_new)}</td>
                <td className="number">{formatCount(batch.rows_duplicate)}</td>
                <td className="number">{formatCount(batch.rows_pending_skipped)}</td>
                <td className="number">
                  {batch.balance_cents === null ? '–' : formatCents(batch.balance_cents)}
                  {batch.balance_date !== null && (
                    <div className="note">am {formatDate(batch.balance_date)}</div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
