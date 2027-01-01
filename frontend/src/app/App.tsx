import { useMemo, useState } from 'react'
import { formatCents, formatDate } from '../components/format'
import { useAccounts } from '../features/accounts/api'
import { BackupPage } from '../features/backup/BackupPage'
import { ImportPage } from '../features/import/ImportPage'
import { ReportPage } from '../features/reports/ReportPage'
import { CategoriesAndRulesPage } from '../features/rules/CategoriesAndRulesPage'
import { TransactionsPage } from '../features/transactions/TransactionsPage'
import { NavigationContext, type Route, type ViewId } from './navigation'

const VIEWS: readonly { id: ViewId; label: string }[] = [
  { id: 'reports', label: 'Auswertung' },
  { id: 'transactions', label: 'Umsätze' },
  { id: 'rules', label: 'Kategorien & Regeln' },
  { id: 'import', label: 'Import' },
  { id: 'backup', label: 'Sicherung' },
]

/** All views but the import, which stays mounted (see `App`). */
function CurrentView({ route }: { route: Exclude<Route, { view: 'import' }> }) {
  switch (route.view) {
    case 'reports':
      return <ReportPage />
    case 'backup':
      return <BackupPage />
    case 'rules':
      return <CategoriesAndRulesPage initialTab={route.tab} />
    case 'transactions':
      return <TransactionsPage initialFilter={route.filter} initialMode={route.mode} />
  }
}

function AccountStatus() {
  const accounts = useAccounts()

  if (accounts.isPending) {
    return <p className="account">Verbinde …</p>
  }
  if (accounts.isError) {
    return (
      <p role="alert" className="account">
        Keine Verbindung zum Backend: {accounts.error.message}
      </p>
    )
  }
  const account = accounts.data.at(0)
  if (account === undefined) {
    return <p className="account">Noch kein Konto importiert</p>
  }
  return (
    <p className="account">
      <strong>{account.name}</strong>
      {account.balance_cents !== null && (
        <>
          {' '}
          {formatCents(account.balance_cents)}
          {account.balance_date !== null && <> am {formatDate(account.balance_date)}</>}
        </>
      )}
    </p>
  )
}

export function App() {
  const [route, setRoute] = useState<Route>({ view: 'reports' })
  // Every navigation remounts the view, so it starts from the route's state.
  const [visit, setVisit] = useState(0)
  // The import keeps a started import (file, category mapping) while the user
  // looks at other views, so it is only hidden once it has been opened.
  const [importOpened, setImportOpened] = useState(false)
  if (route.view === 'import' && !importOpened) {
    setImportOpened(true)
  }
  const navigation = useMemo(
    () => ({
      route,
      navigate: (next: Route) => {
        setRoute(next)
        setVisit((n) => n + 1)
      },
    }),
    [route],
  )

  return (
    <NavigationContext value={navigation}>
      <div className="shell">
        <header className="shell__header">
          <span className="shell__title">LocalLedger</span>
          <nav aria-label="Hauptnavigation">
            {VIEWS.map((entry) => (
              <button
                key={entry.id}
                type="button"
                aria-current={route.view === entry.id ? 'page' : undefined}
                onClick={() => {
                  navigation.navigate({ view: entry.id })
                }}
              >
                {entry.label}
              </button>
            ))}
          </nav>
          <AccountStatus />
        </header>
        <main>
          {route.view !== 'import' && <CurrentView key={visit} route={route} />}
          {importOpened && (
            <div hidden={route.view !== 'import'}>
              <ImportPage />
            </div>
          )}
        </main>
      </div>
    </NavigationContext>
  )
}
