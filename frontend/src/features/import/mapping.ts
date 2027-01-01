import type { Schemas } from '../../api/types'
import type { CategoryMapping, SourceCategory } from './finanzblickApi'

export type CategoryKind = Schemas['CategoryKind']

/** The user's decision for one category of the file. */
export interface Choice {
  /** `'new'`, `'none'` or the id of an existing category. */
  target: string
  newName: string
  /** Main category of a new category; empty = it is a main category itself. */
  newParent: string
  newKind: CategoryKind
}

export const sourceKey = (source: { parent: string | null; name: string }): string =>
  `${source.parent ?? ''}\u0000${source.name}`

/** Take the matching category if there is one, else create it like in Finanzblick. */
export function defaultChoice(source: SourceCategory): Choice {
  return {
    target:
      source.suggested_category_id === null ? 'new' : String(source.suggested_category_id),
    newName: source.name,
    newParent: source.parent === null || source.parent === source.name ? '' : source.parent,
    newKind: source.suggested_kind,
  }
}

/**
 * The user's choice, or the default. A target that no longer exists (deleted
 * while the import was open) falls back to "new".
 */
export function currentChoice(
  source: SourceCategory,
  stored: Choice | undefined,
  categories: readonly { id: number }[],
): Choice {
  const choice = stored ?? defaultChoice(source)
  const exists =
    choice.target === 'new' ||
    choice.target === 'none' ||
    categories.some((c) => String(c.id) === choice.target)
  return exists ? choice : { ...choice, target: 'new' }
}

export function toMapping(source: SourceCategory, choice: Choice): CategoryMapping {
  const base = { parent: source.parent, name: source.name }
  if (choice.target === 'none') {
    return { ...base, action: 'none' }
  }
  if (choice.target === 'new') {
    return {
      ...base,
      action: 'new',
      new_name: choice.newName.trim(),
      new_parent: choice.newParent || null,
      new_kind: choice.newKind,
    }
  }
  return { ...base, action: 'existing', category_id: Number(choice.target) }
}
