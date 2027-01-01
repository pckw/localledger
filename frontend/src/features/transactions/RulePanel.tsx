import { Drawer } from '../../components/Drawer'
import { plural } from '../../components/format'
import type { Category } from '../categories/api'
import { useSaveRule } from '../rules/api'
import { RuleForm, type RuleDraftInput } from '../rules/RuleForm'

export type { RuleDraftInput }

interface RulePanelProps {
  initial: RuleDraftInput
  categories: readonly Category[]
  onClose: () => void
}

/** Create a rule from a transaction or a counterparty group, test it and apply it. */
export function RulePanel({ initial, categories, onClose }: RulePanelProps) {
  const save = useSaveRule()

  return (
    <Drawer label="Regel erstellen" onClose={onClose}>
      {save.isSuccess ? (
        <section className="panel" aria-label="Regel gespeichert">
          <p role="status">
            Regel „{save.data.rule.name}“ gespeichert.{' '}
            {plural(save.data.changed, 'Umsatz wurde', 'Umsätze wurden')} neu zugeordnet.
          </p>
          <button type="button" autoFocus onClick={onClose}>
            Schließen
          </button>
        </section>
      ) : (
        <RuleForm
          title="Regel erstellen"
          initial={initial}
          ruleId={null}
          categories={categories}
          saving={save.isPending}
          error={save.error}
          onSave={(draft) => {
            save.mutate({ draft, ruleId: null })
          }}
          onCancel={onClose}
        />
      )}
    </Drawer>
  )
}
