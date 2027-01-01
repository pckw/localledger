import { Fragment, useLayoutEffect, useRef, useState } from 'react'
import { formatCents, formatCount, formatDate, plural } from '../components/format'
import { useAccounts } from '../features/accounts/api'
import { BackupPage } from '../features/backup/BackupPage'
import { ImportPage } from '../features/import/ImportPage'
import { ReportPage } from '../features/reports/ReportPage'
import { CategoriesAndRulesPage } from '../features/rules/CategoriesAndRulesPage'
import { useUncategorizedCount } from '../features/transactions/api'
import { TransactionsPage } from '../features/transactions/TransactionsPage'
import { NavigationContext, type Route, type ViewId } from './navigation'

const VIEWS: readonly { id: ViewId; label: string }[] = [
  { id: 'reports', label: 'Auswertung' },
  { id: 'transactions', label: 'Umsätze' },
  { id: 'rules', label: 'Kategorien & Regeln' },
  { id: 'import', label: 'Import' },
  { id: 'backup', label: 'Sicherung' },
]

/** Number of transactions still to be categorized; leads to them, grouped by counterparty. */
function OpenTransactions({ onOpen }: { onOpen: () => void }) {
  const count = useUncategorizedCount().data ?? 0
  if (count === 0) {
    return null
  }
  const label = `${plural(count, 'Umsatz', 'Umsätze')} ohne Kategorie: jetzt zuordnen`
  return (
    <button type="button" className="nav-count" aria-label={label} title={label} onClick={onOpen}>
      {formatCount(count)}
    </button>
  )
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

type TransactionsRoute = Extract<Route, { view: 'transactions' }>

/** The start state of the transaction list; a new `id` starts it afresh. */
interface TransactionsVisit {
  id: number
  route: TransactionsRoute
  fromReport: boolean
}

/** Puts every view back to where it was scrolled to when the user left it. */
function useScrollPerView(view: ViewId): () => void {
  const positions = useRef<Partial<Record<ViewId, number>>>({})
  useLayoutEffect(() => {
    window.scrollTo(0, positions.current[view] ?? 0)
  }, [view])
  return () => {
    positions.current[view] = window.scrollY
  }
}

export function App() {
  const [route, setRoute] = useState<Route>({ view: 'reports' })
  // The report, the transactions and the import keep their state (period, filter,
  // started import) while the user looks at other views: once opened, they are only hidden.
  const [opened, setOpened] = useState<ReadonlySet<ViewId>>(new Set<ViewId>(['reports']))
  const [transactions, setTransactions] = useState<TransactionsVisit>({
    id: 0,
    route: { view: 'transactions' },
    fromReport: false,
  })
  const rememberScroll = useScrollPerView(route.view)

  function navigate(next: Route) {
    if (next.view !== route.view) {
      rememberScroll()
    }
    if (next.view === 'transactions' && (next.filter ?? next.mode) !== undefined) {
      setTransactions({
        id: transactions.id + 1,
        route: next,
        fromReport: route.view === 'reports',
      })
    }
    setOpened(new Set(opened).add(next.view))
    setRoute(next)
  }

  return (
    <NavigationContext value={{ route, navigate }}>
      <div className="shell">
        <header className="shell__header">
          <span className="shell__title">LocalLedger</span>
          <nav aria-label="Hauptnavigation">
            {VIEWS.map((entry) => (
              <Fragment key={entry.id}>
                <button
                  type="button"
                  aria-current={route.view === entry.id ? 'page' : undefined}
                  onClick={() => {
                    navigate({ view: entry.id })
                  }}
                >
                  {entry.label}
                </button>
                {entry.id === 'transactions' && (
                  <OpenTransactions
                    onOpen={() => {
                      navigate({
                        view: 'transactions',
                        filter: { category: 'none' },
                        mode: 'groups',
                      })
                    }}
                  />
                )}
              </Fragment>
            ))}
          </nav>
          <AccountStatus />
        </header>
        <main>
          <div hidden={route.view !== 'reports'}>
            <ReportPage />
          </div>
          {opened.has('transactions') && (
            <div hidden={route.view !== 'transactions'}>
              <TransactionsPage
                key={transactions.id}
                initialFilter={transactions.route.filter}
                initialMode={transactions.route.mode}
                onBackToReport={
                  transactions.fromReport
                    ? () => {
                        navigate({ view: 'reports' })
                      }
                    : undefined
                }
              />
            </div>
          )}
          {route.view === 'rules' && <CategoriesAndRulesPage initialTab={route.tab} />}
          {opened.has('import') && (
            <div hidden={route.view !== 'import'}>
              <ImportPage />
            </div>
          )}
          {route.view === 'backup' && <BackupPage />}
        </main>
      </div>
    </NavigationContext>
  )
}
