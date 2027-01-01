import { useEffect, useRef, useState, type ReactNode } from 'react'

/**
 * Panel at the right edge of the window, visible wherever the page is scrolled to.
 * Focuses its first field when it opens and gives the focus back when it closes;
 * the page beside it stays usable.
 */
export function Drawer({
  label,
  onClose,
  children,
}: {
  label: string
  onClose: () => void
  children: ReactNode
}) {
  const ref = useRef<HTMLDivElement>(null)
  const [opener] = useState(() => document.activeElement)

  useEffect(() => {
    const drawer = ref.current
    drawer?.querySelector<HTMLElement>('input, select, button')?.focus()
    return () => {
      const active = document.activeElement
      const focusIsLost = active === null || active === document.body || drawer?.contains(active)
      if (focusIsLost && opener instanceof HTMLElement) {
        opener.focus({ preventScroll: true })
      }
    }
  }, [opener])

  return (
    <div
      ref={ref}
      className="drawer"
      role="dialog"
      aria-label={label}
      onKeyDown={(event) => {
        if (event.key === 'Escape') {
          onClose()
        }
      }}
    >
      {children}
    </div>
  )
}
