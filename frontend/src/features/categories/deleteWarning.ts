import { plural } from '../../components/format'
import type { Category } from './api'

/** Confirmation text for deleting a category; `null` if nothing else is affected. */
export function deleteWarning(category: Category, children: readonly Category[]): string | null {
  const all = [category, ...children]
  const transactions = all.reduce((sum, c) => sum + c.transaction_count, 0)
  const rules = all.reduce((sum, c) => sum + c.rule_count, 0)
  if (transactions === 0 && rules === 0 && children.length === 0) {
    return null
  }
  const lines = [`Kategorie „${category.name}“ löschen?`]
  if (children.length > 0) {
    lines.push(
      children.length === 1
        ? 'Die Unterkategorie wird mitgelöscht.'
        : `Die ${String(children.length)} Unterkategorien werden mitgelöscht.`,
    )
  }
  if (transactions > 0) {
    lines.push(
      `${plural(transactions, 'Umsatz ist', 'Umsätze sind')} danach ohne Kategorie und für Regeln wieder frei.`,
    )
  }
  if (rules > 0) {
    lines.push(
      `${plural(rules, 'Regel', 'Regeln')} für diese Kategorie ${rules === 1 ? 'wird' : 'werden'} gelöscht.`,
    )
  }
  lines.push('Das lässt sich nicht rückgängig machen. Archivieren behält dagegen alles.')
  return lines.join('\n\n')
}
