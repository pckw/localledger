/** Main categories switched off in the timeline; null = uncategorized. */
export type HiddenCategories = ReadonlySet<number | null>

/**
 * Switches one category on or off. `available` are the categories with amounts
 * in the shown months, `all` also the ones without. If a single one of several
 * remains, all others are switched off, so that it stays the only one when
 * another period brings up further categories.
 */
export function toggleCategory(
  hidden: HiddenCategories,
  id: number | null,
  available: readonly (number | null)[],
  all: readonly (number | null)[],
): HiddenCategories {
  const next = new Set(hidden)
  if (!next.delete(id)) {
    next.add(id)
  }
  const selected = available.filter((other) => !next.has(other))
  return available.length > 1 && selected.length === 1
    ? new Set(all.filter((other) => other !== selected[0]))
    : next
}
