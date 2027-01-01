import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { apiGetQuery } from '../../api/client'
import type { Schemas } from '../../api/types'
import { yearStart } from './period'

export type CategoryReport = Schemas['CategoryReportOut']
export type ReportRow = Schemas['ReportRowOut']

export function useCategoryReport(from: string, to: string, includeTransfers: boolean) {
  return useQuery({
    queryKey: ['reports', 'by-category', from, to, includeTransfers],
    queryFn: () =>
      apiGetQuery('/api/reports/by-category', {
        from,
        to,
        include_transfers: includeTransfers,
      }),
    placeholderData: keepPreviousData,
  })
}

export type MonthRow = Schemas['MonthRowOut']

/**
 * Monthly sums for the shown months, plus the months since January of the first
 * year, which running totals need. `from` is returned with the rows so that
 * both still match while the previous data is shown as a placeholder.
 */
export function useMonthlyReport(from: string, to: string, includeTransfers: boolean) {
  return useQuery({
    queryKey: ['reports', 'monthly', from, to, includeTransfers],
    queryFn: async () => ({
      from,
      rows: await apiGetQuery('/api/reports/monthly', {
        from: yearStart(from),
        to,
        include_transfers: includeTransfers,
      }),
    }),
    placeholderData: keepPreviousData,
  })
}

export type RunningCosts = Schemas['RunningCostsOut']
export type RunningCostRow = Schemas['RunningCostRowOut']

/** Averages over the last `months` complete months (fewer if not enough are available). */
export function useRunningCosts(months: number) {
  return useQuery({
    queryKey: ['reports', 'running-costs', months],
    queryFn: () => apiGetQuery('/api/reports/running-costs', { months }),
    placeholderData: keepPreviousData,
  })
}

/** Date of the newest transaction, to open the report where the data is. */
export function useNewestBookingDate() {
  return useQuery({
    queryKey: ['transactions', 'newest'],
    queryFn: async () => {
      const page = await apiGetQuery('/api/transactions', { limit: 1 })
      return page.items.at(0)?.booking_date ?? null
    },
  })
}
