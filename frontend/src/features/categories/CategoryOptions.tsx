import { categoryTree, type Category } from './api'

/**
 * `<option>`s for all assignable categories, grouped by main category. Archived
 * categories only appear when they are the current value (`keepId`).
 */
export function CategoryOptions({
  categories,
  keepId = null,
}: {
  categories: readonly Category[]
  keepId?: number | null
}) {
  const visible = categories.filter((c) => !c.archived || c.id === keepId)
  return (
    <>
      {categoryTree(visible, { includeArchived: true }).map(({ main, children }) => (
        <optgroup key={main.id} label={main.name}>
          <option value={String(main.id)}>{main.name} (allgemein)</option>
          {children.map((child) => (
            <option key={child.id} value={String(child.id)}>
              {child.name}
            </option>
          ))}
        </optgroup>
      ))}
    </>
  )
}
