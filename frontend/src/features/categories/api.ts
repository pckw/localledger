import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiDelete, apiGet, apiPatchJson, apiPostJson } from '../../api/client'
import type { Schemas } from '../../api/types'

export type Category = Schemas['CategoryOut']

export const categoriesKey = ['categories'] as const

export function useCategories() {
  return useQuery({ queryKey: categoriesKey, queryFn: () => apiGet('/api/categories') })
}

export interface CategoryGroup {
  main: Category
  children: Category[]
}

function byOrder(a: Category, b: Category): number {
  return a.sort_order - b.sort_order || a.name.localeCompare(b.name, 'de')
}

/** Main categories with their subcategories, in display order. */
export function categoryTree(
  categories: readonly Category[],
  { includeArchived = false }: { includeArchived?: boolean } = {},
): CategoryGroup[] {
  const visible = categories.filter((c) => includeArchived || !c.archived)
  return visible
    .filter((c) => c.parent_id === null)
    .sort(byOrder)
    .map((main) => ({
      main,
      children: visible.filter((c) => c.parent_id === main.id).sort(byOrder),
    }))
}

/** "Main › Sub" for display. */
export function categoryLabel(categories: readonly Category[], id: number | null): string {
  if (id === null) {
    return ''
  }
  const category = categories.find((c) => c.id === id)
  if (category === undefined) {
    return `Kategorie ${String(id)}`
  }
  const parent =
    category.parent_id === null ? undefined : categories.find((c) => c.id === category.parent_id)
  return parent === undefined ? category.name : `${parent.name} › ${category.name}`
}

export type CategoryKind = Schemas['CategoryKind']

export const KIND_LABELS: Record<CategoryKind, string> = {
  expense: 'Ausgabe',
  income: 'Einnahme',
  transfer: 'Umbuchung',
}

/** Category changes affect lists, reports and rules; refresh all server state. */
function useInvalidateAll() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries()
}

export function useCreateCategory() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (body: Schemas['CategoryCreateIn']) =>
      apiPostJson<Category>('/api/categories', body),
    onSuccess: invalidate,
  })
}

export function useUpdateCategory() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: ({ id, changes }: { id: number; changes: Schemas['CategoryUpdateIn'] }) =>
      apiPatchJson<Category>(`/api/categories/${String(id)}`, changes),
    onSuccess: invalidate,
  })
}

export function useDeleteCategory() {
  const invalidate = useInvalidateAll()
  return useMutation({
    mutationFn: (id: number) => apiDelete(`/api/categories/${String(id)}`),
    onSuccess: invalidate,
  })
}
