import { useState } from 'react'
import { CategoriesPanel } from '../categories/CategoriesPanel'
import { useCategories } from '../categories/api'
import { RulesPanel } from './RulesPanel'

type Tab = 'rules' | 'categories'

const TABS: [Tab, string][] = [
  ['rules', 'Regeln'],
  ['categories', 'Kategorien'],
]

export function CategoriesAndRulesPage({ initialTab = 'rules' }: { initialTab?: Tab }) {
  const [tab, setTab] = useState(initialTab)
  const categories = useCategories()

  if (categories.isPending) {
    return <p>Lade …</p>
  }
  if (categories.isError) {
    return <p role="alert">{categories.error.message}</p>
  }

  return (
    <div className="page page--wide">
      <h1>Kategorien & Regeln</h1>
      <div className="segmented tabs" role="group" aria-label="Bereich">
        {TABS.map(([id, label]) => (
          <button
            key={id}
            type="button"
            aria-pressed={tab === id}
            onClick={() => {
              setTab(id)
            }}
          >
            {label}
          </button>
        ))}
      </div>
      {tab === 'rules' && <RulesPanel categories={categories.data} />}
      {tab === 'categories' && <CategoriesPanel categories={categories.data} />}
    </div>
  )
}
