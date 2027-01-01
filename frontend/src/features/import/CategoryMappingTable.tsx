import { formatCents, formatCount } from '../../components/format'
import { categoryTree, KIND_LABELS, type Category } from '../categories/api'
import { CategoryOptions } from '../categories/CategoryOptions'
import type { SourceCategory } from './finanzblickApi'
import { currentChoice, sourceKey, type CategoryKind, type Choice } from './mapping'

const KINDS: CategoryKind[] = ['expense', 'income', 'transfer']

const fold = (name: string) => name.trim().toLocaleLowerCase('de')

/** One row per category of the file: which category of the app it becomes. */
export function CategoryMappingTable({
  sources,
  categories,
  choices,
  onChange,
}: {
  sources: readonly SourceCategory[]
  categories: readonly Category[]
  choices: ReadonlyMap<string, Choice>
  onChange: (key: string, choice: Choice) => void
}) {
  const mains = categoryTree(categories).map((group) => group.main)
  const existing = new Set(mains.map((main) => fold(main.name)))
  // Main categories that do not exist yet but are named in the file.
  const planned = [...new Set(sources.flatMap((s) => (s.parent === null ? [] : [s.parent])))]
    .filter((name) => !existing.has(fold(name)))
    .sort((a, b) => a.localeCompare(b, 'de'))
  const parents = [...mains.map((main) => main.name), ...planned]

  return (
    <div className="table-scroll">
      <table>
        <caption>Kategorien zuordnen</caption>
        <thead>
          <tr>
            <th scope="col">Kategorie in Finanzblick</th>
            <th scope="col" className="number">
              Umsätze
            </th>
            <th scope="col" className="number">
              Summe
            </th>
            <th scope="col">Kategorie in der App</th>
          </tr>
        </thead>
        <tbody>
          {sources.map((source) => {
            const key = sourceKey(source)
            const choice = currentChoice(source, choices.get(key), categories)
            const label =
              source.parent === null || source.parent === source.name
                ? source.name
                : `${source.parent} › ${source.name}`
            // A new main category needs a kind; subcategories inherit it.
            const needsKind =
              choice.newParent === '' || !existing.has(fold(choice.newParent))
            const matched = parents.find((p) => fold(p) === fold(choice.newParent))
            return (
              <tr key={key}>
                <th scope="row">{label}</th>
                <td className="number">{formatCount(source.count)}</td>
                <td className="number">{formatCents(source.total_cents)}</td>
                <td>
                  <div className="mapping">
                    <select
                      aria-label={`Ziel für ${label}`}
                      value={choice.target}
                      onChange={(event) => {
                        onChange(key, { ...choice, target: event.target.value })
                      }}
                    >
                      <option value="new">Neu anlegen</option>
                      <option value="none">Keine Kategorie</option>
                      <CategoryOptions categories={categories} />
                    </select>
                    {choice.target === 'new' && (
                      <>
                        <input
                          aria-label={`Name der neuen Kategorie für ${label}`}
                          value={choice.newName}
                          maxLength={200}
                          required
                          onChange={(event) => {
                            onChange(key, { ...choice, newName: event.target.value })
                          }}
                        />
                        <select
                          aria-label={`Hauptkategorie für ${label}`}
                          value={matched ?? ''}
                          onChange={(event) => {
                            onChange(key, { ...choice, newParent: event.target.value })
                          }}
                        >
                          <option value="">als Hauptkategorie</option>
                          {parents.map((parent) => (
                            <option key={parent} value={parent}>
                              unter {parent}
                              {existing.has(fold(parent)) ? '' : ' (neu)'}
                            </option>
                          ))}
                        </select>
                        {needsKind && (
                          <select
                            aria-label={`Art für ${label}`}
                            value={choice.newKind}
                            onChange={(event) => {
                              onChange(key, {
                                ...choice,
                                newKind: event.target.value as CategoryKind,
                              })
                            }}
                          >
                            {KINDS.map((kind) => (
                              <option key={kind} value={kind}>
                                {KIND_LABELS[kind]}
                              </option>
                            ))}
                          </select>
                        )}
                      </>
                    )}
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
