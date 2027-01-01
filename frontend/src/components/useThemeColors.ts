import { useEffect, useState } from 'react'

const NAMES = ['text', 'muted', 'border', 'surface', 'income', 'expense', 'accent'] as const

type ThemeColors = Record<(typeof NAMES)[number], string>

function read(): ThemeColors {
  const style = getComputedStyle(document.documentElement)
  const entries = NAMES.map((name) => [name, style.getPropertyValue(`--${name}`).trim()] as const)
  return Object.fromEntries(entries) as ThemeColors
}

/** The CSS theme colors, for drawing that cannot use CSS variables itself. */
export function useThemeColors(): ThemeColors {
  const [colors, setColors] = useState(read)
  useEffect(() => {
    // jsdom has no matchMedia.
    if (typeof window.matchMedia !== 'function') {
      return
    }
    const query = window.matchMedia('(prefers-color-scheme: dark)')
    const update = () => {
      setColors(read())
    }
    query.addEventListener('change', update)
    return () => {
      query.removeEventListener('change', update)
    }
  }, [])
  return colors
}
