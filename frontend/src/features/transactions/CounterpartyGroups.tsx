import { formatCents, formatCount, formatDate } from '../../components/format'
import type { CounterpartyGroup } from './api'

interface CounterpartyGroupsProps {
  groups: readonly CounterpartyGroup[]
  onShow: (counterparty: string) => void
  onCreateRule: (group: CounterpartyGroup) => void
}

/** Transactions grouped by counterparty, most frequent first (for the initial categorization). */
export function CounterpartyGroups({ groups, onShow, onCreateRule }: CounterpartyGroupsProps) {
  if (groups.length === 0) {
    return <p>Keine Umsätze für diesen Filter.</p>
  }
  return (
    <table>
      <thead>
        <tr>
          <th scope="col">Gegenpartei</th>
          <th scope="col" className="number">
            Umsätze
          </th>
          <th scope="col" className="number">
            Ohne Kategorie
          </th>
          <th scope="col" className="number">
            Summe
          </th>
          <th scope="col">Zeitraum</th>
          <th scope="col">
            <span className="visually-hidden">Aktionen</span>
          </th>
        </tr>
      </thead>
      <tbody>
        {groups.map((group) => (
          <tr key={group.counterparty}>
            <td>{group.counterparty || '(ohne Gegenpartei)'}</td>
            <td className="number">{formatCount(group.count)}</td>
            <td className="number">{formatCount(group.uncategorized_count)}</td>
            <td className={`number ${group.total_cents < 0 ? 'expense' : 'income'}`}>
              {formatCents(group.total_cents)}
            </td>
            <td>
              {formatDate(group.first_date)} bis {formatDate(group.last_date)}
            </td>
            <td>
              <div className="row-actions">
                <button
                  type="button"
                  className="link"
                  onClick={() => {
                    onShow(group.counterparty)
                  }}
                >
                  Umsätze zeigen
                </button>
                {group.counterparty !== '' && (
                  <button
                    type="button"
                    className="link"
                    onClick={() => {
                      onCreateRule(group)
                    }}
                  >
                    Als Regel …
                  </button>
                )}
              </div>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
