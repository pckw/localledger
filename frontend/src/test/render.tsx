import { QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { NavigationContext, type Route } from '../app/navigation'
import { createQueryClient } from '../app/queryClient'

/**
 * Renders with a fresh query client that does not retry failed requests and a
 * navigation that only records where it was asked to go.
 */
export function renderWithClient(
  ui: ReactElement,
  { navigate = () => undefined }: { navigate?: (route: Route) => void } = {},
) {
  const client = createQueryClient()
  client.setDefaultOptions({ queries: { ...client.getDefaultOptions().queries, retry: false } })
  return render(
    <QueryClientProvider client={client}>
      <NavigationContext value={{ route: { view: 'import' }, navigate }}>{ui}</NavigationContext>
    </QueryClientProvider>,
  )
}
