import { createContext, useContext } from 'react'
import type { TransactionFilter, TransactionMode } from '../features/transactions/filter'

/** Where the app is; views receive their start state from here (no URL routing needed). */
export type Route =
  | { view: 'reports' }
  | { view: 'import' }
  | { view: 'rules'; tab?: 'rules' | 'categories' }
  | { view: 'backup' }
  | { view: 'transactions'; filter?: TransactionFilter; mode?: TransactionMode }

export type ViewId = Route['view']

export interface Navigation {
  route: Route
  navigate: (route: Route) => void
}

export const NavigationContext = createContext<Navigation | null>(null)

export function useNavigation(): Navigation {
  const navigation = useContext(NavigationContext)
  if (navigation === null) {
    throw new Error('useNavigation outside of NavigationContext')
  }
  return navigation
}
