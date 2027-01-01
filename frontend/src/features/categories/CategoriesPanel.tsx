import { useId, useState } from 'react'
import { formatCount } from '../../components/format'
import { deleteWarning } from './deleteWarning'
import {
  categoryTree,
  KIND_LABELS,
  useCreateCategory,
  useDeleteCategory,
  useUpdateCategory,
  type Category,
  type CategoryKind,
} from './api'

const DEFAULT_COLOR = '#7a8699'

function NewCategoryForm({
  parent,
  onDone,
}: {
  parent: Category | null
  onDone: () => void
}) {
  const id = useId()
  const [name, setName] = useState('')
  const [kind, setKind] = useState<CategoryKind>('expense')
  const create = useCreateCategory()

  return (
    <form
      className="inline-form"
      aria-label={parent === null ? 'Neue Hauptkategorie' : `Neue Unterkategorie von ${parent.name}`}
      onSubmit={(event) => {
        event.preventDefault()
        create.mutate(
          parent === null
            ? { name: name.trim(), kind }
            : { name: name.trim(), parent_id: parent.id },
          { onSuccess: onDone },
        )
      }}
    >
      <label htmlFor={`${id}-name`} className="visually-hidden">
        Name
      </label>
      <input
        id={`${id}-name`}
        placeholder={parent === null ? 'Neue Hauptkategorie' : 'Neue Unterkategorie'}
        value={name}
        autoFocus={parent !== null}
        onChange={(event) => {
          setName(event.target.value)
        }}
      />
      {parent === null && (
        <select
          aria-label="Art"
          value={kind}
          onChange={(event) => {
            setKind(event.target.value as CategoryKind)
          }}
        >
          {Object.entries(KIND_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      )}
      <button type="submit" className="primary" disabled={name.trim() === '' || create.isPending}>
        Anlegen
      </button>
      {parent !== null && (
        <button type="button" onClick={onDone}>
          Abbrechen
        </button>
      )}
      {create.isError && <span role="alert">{create.error.message}</span>}
    </form>
  )
}

function CategoryRow({
  category,
  mains,
  allChildren,
  onAddChild,
}: {
  category: Category
  mains: readonly Category[]
  /** All subcategories, archived ones included (they are deleted too). */
  allChildren: readonly Category[]
  onAddChild: (() => void) | null
}) {
  const [editing, setEditing] = useState(false)
  const [name, setName] = useState(category.name)
  const update = useUpdateCategory()
  const remove = useDeleteCategory()
  const isMain = category.parent_id === null
  const error = update.error ?? remove.error

  return (
    <tr className={isMain ? 'category-row' : 'category-row category-row--child'}>
      <td>
        <span className="category-name">
          <input
            type="color"
            aria-label={`Farbe von ${category.name}`}
            value={category.color ?? DEFAULT_COLOR}
            onChange={(event) => {
              update.mutate({ id: category.id, changes: { color: event.target.value } })
            }}
          />
          {editing ? (
            <form
              className="inline-form"
              onSubmit={(event) => {
                event.preventDefault()
                update.mutate(
                  { id: category.id, changes: { name: name.trim() } },
                  {
                    onSuccess: () => {
                      setEditing(false)
                    },
                  },
                )
              }}
            >
              <input
                aria-label={`Neuer Name für ${category.name}`}
                value={name}
                autoFocus
                onChange={(event) => {
                  setName(event.target.value)
                }}
              />
              <button type="submit" disabled={name.trim() === ''}>
                Speichern
              </button>
              <button
                type="button"
                onClick={() => {
                  setName(category.name)
                  setEditing(false)
                }}
              >
                Abbrechen
              </button>
            </form>
          ) : (
            <span className={category.archived ? 'archived' : undefined}>
              {category.name}
              {category.archived && ' (archiviert)'}
            </span>
          )}
        </span>
        {error !== null && (
          <div role="alert" className="note">
            {error.message}
          </div>
        )}
      </td>
      <td>{isMain ? KIND_LABELS[category.kind] : ''}</td>
      <td>
        <input
          type="checkbox"
          aria-label={`${category.name} zu den laufenden Kosten zählen`}
          checked={category.running_cost}
          disabled={update.isPending}
          onChange={(event) => {
            update.mutate({ id: category.id, changes: { running_cost: event.target.checked } })
          }}
        />
      </td>
      <td className="number">{formatCount(category.transaction_count)}</td>
      <td className="number">{formatCount(category.rule_count)}</td>
      <td>
        {!isMain && (
          <select
            aria-label={`Hauptkategorie von ${category.name}`}
            value={String(category.parent_id)}
            onChange={(event) => {
              update.mutate({
                id: category.id,
                changes: { parent_id: Number(event.target.value) },
              })
            }}
          >
            {mains.map((main) => (
              <option key={main.id} value={String(main.id)}>
                {main.name}
              </option>
            ))}
          </select>
        )}
      </td>
      <td>
        <div className="row-actions">
          {!editing && (
            <button
              type="button"
              className="link"
              onClick={() => {
                setEditing(true)
              }}
            >
              Umbenennen
            </button>
          )}
          {onAddChild !== null && (
            <button type="button" className="link" onClick={onAddChild}>
              Unterkategorie …
            </button>
          )}
          <button
            type="button"
            className="link"
            onClick={() => {
              update.mutate({ id: category.id, changes: { archived: !category.archived } })
            }}
          >
            {category.archived ? 'Wiederherstellen' : 'Archivieren'}
          </button>
          <button
            type="button"
            className="link"
            onClick={() => {
              const warning = deleteWarning(category, allChildren)
              if (warning === null || window.confirm(warning)) {
                remove.mutate(category.id)
              }
            }}
          >
            Löschen
          </button>
        </div>
      </td>
    </tr>
  )
}

/** Category tree with create, rename, move, color, archive and delete. */
export function CategoriesPanel({ categories }: { categories: readonly Category[] }) {
  const [showArchived, setShowArchived] = useState(false)
  const [addingTo, setAddingTo] = useState<number | null>(null)
  const tree = categoryTree(categories, { includeArchived: showArchived })
  const mains = categoryTree(categories).map((group) => group.main)

  return (
    <section className="panel" aria-label="Kategorien">
      <div className="toolbar">
        <NewCategoryForm
          parent={null}
          onDone={() => {
            setAddingTo(null)
          }}
        />
        <label className="checkbox">
          <input
            type="checkbox"
            checked={showArchived}
            onChange={(event) => {
              setShowArchived(event.target.checked)
            }}
          />
          Archivierte zeigen
        </label>
      </div>
      <p className="hint">
        Archivierte Kategorien behalten ihre Umsätze und Auswertungen, werden aber nicht mehr zur
        Auswahl angeboten. Beim Löschen werden Unterkategorien und Regeln der Kategorie mitgelöscht,
        ihre Umsätze sind danach ohne Kategorie. Unterkategorien übernehmen die Art ihrer
        Hauptkategorie.
      </p>
      <p className="hint">
        „Laufende Kosten“ legt fest, welche Kategorien in der Auswertung „Laufende Kosten“ zählen. Bei
        einer Hauptkategorie gilt die Auswahl auch für alle ihre Unterkategorien, die sich danach
        einzeln ändern lassen.
      </p>
      <table>
        <thead>
          <tr>
            <th scope="col">Kategorie</th>
            <th scope="col">Art</th>
            <th scope="col">Laufende Kosten</th>
            <th scope="col" className="number">
              Umsätze
            </th>
            <th scope="col" className="number">
              Regeln
            </th>
            <th scope="col">Gehört zu</th>
            <th scope="col">
              <span className="visually-hidden">Aktionen</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {tree.map(({ main, children }) => (
            <CategoryGroupRows
              key={main.id}
              main={main}
              subcategories={children}
              allChildren={categories.filter((c) => c.parent_id === main.id)}
              mains={mains}
              adding={addingTo === main.id}
              onAdd={() => {
                setAddingTo(main.id)
              }}
              onAddDone={() => {
                setAddingTo(null)
              }}
            />
          ))}
        </tbody>
      </table>
    </section>
  )
}

function CategoryGroupRows({
  main,
  subcategories,
  allChildren,
  mains,
  adding,
  onAdd,
  onAddDone,
}: {
  main: Category
  subcategories: readonly Category[]
  allChildren: readonly Category[]
  mains: readonly Category[]
  adding: boolean
  onAdd: () => void
  onAddDone: () => void
}) {
  return (
    <>
      <CategoryRow
        category={main}
        mains={mains}
        allChildren={allChildren}
        onAddChild={main.archived ? null : onAdd}
      />
      {subcategories.map((child) => (
        <CategoryRow
          key={child.id}
          category={child}
          mains={mains}
          allChildren={[]}
          onAddChild={null}
        />
      ))}
      {adding && (
        <tr className="category-row--child">
          <td colSpan={7}>
            <NewCategoryForm parent={main} onDone={onAddDone} />
          </td>
        </tr>
      )}
    </>
  )
}
