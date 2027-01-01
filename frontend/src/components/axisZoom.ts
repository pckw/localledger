/** Visible part of a value axis. */
export interface ValueRange {
  min: number
  max: number
}

/** The axis can be stretched at most by this factor. */
const MAX_ZOOM = 200

function span(range: ValueRange): number {
  return range.max - range.min
}

/** Moves the range into `full` without changing its span; `null` = everything visible. */
function clampInto(range: ValueRange, full: ValueRange): ValueRange | null {
  // The tolerance absorbs rounding when zooming out in small steps.
  if (span(range) >= span(full) * 0.999) {
    return null
  }
  if (range.min < full.min) {
    return { min: full.min, max: full.min + span(range) }
  }
  if (range.max > full.max) {
    return { min: full.max - span(range), max: full.max }
  }
  return range
}

/**
 * Scales the range by `factor` (below 1 = zoom in); the value `anchor` stays
 * where it is on the screen.
 */
export function zoomRange(
  range: ValueRange,
  full: ValueRange,
  factor: number,
  anchor: number,
): ValueRange | null {
  const limited = Math.max(factor, span(full) / MAX_ZOOM / span(range))
  return clampInto(
    {
      min: anchor - (anchor - range.min) * limited,
      max: anchor + (range.max - anchor) * limited,
    },
    full,
  )
}

export function panRange(range: ValueRange, full: ValueRange, delta: number): ValueRange | null {
  return clampInto({ min: range.min + delta, max: range.max + delta }, full)
}

/** Zero if it is visible (bars start there), otherwise the middle. */
export function defaultAnchor(range: ValueRange): number {
  return range.min <= 0 && range.max >= 0 ? 0 : (range.min + range.max) / 2
}
