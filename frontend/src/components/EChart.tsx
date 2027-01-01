import { BarChart, LineChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { init, use as register, type ECharts, type EChartsCoreOption } from 'echarts/core'
import { SVGRenderer } from 'echarts/renderers'
import { useCallback, useEffect, useRef, useState } from 'react'
import { defaultAnchor, panRange, zoomRange, type ValueRange } from './axisZoom'

register([BarChart, LineChart, GridComponent, LegendComponent, TooltipComponent, SVGRenderer])

const BUTTON_ZOOM = 1.5

/** Bounds of the plot area in pixels; the public API only offers a hit test. */
function gridBounds(instance: ECharts) {
  const inside = (x: number, y: number) => instance.containPixel('grid', [x, y])
  let left = Math.round(instance.getWidth() / 2)
  let top = Math.round(instance.getHeight() / 2)
  let bottom = top
  if (!inside(left, top)) {
    return null
  }
  while (inside(left - 1, top)) left--
  while (inside(left, top - 1)) top--
  while (inside(left, bottom + 1)) bottom++
  return { left, top, bottom }
}

function setValueRange(instance: ECharts, range: ValueRange | null) {
  // The ends of a zoomed range are odd values; label only the round ones between.
  const showEnds = range === null ? null : false
  instance.setOption({
    yAxis: {
      min: range?.min ?? null,
      max: range?.max ?? null,
      axisLabel: { showMinLabel: showEnds, showMaxLabel: showEnds },
    },
  })
}

/**
 * Thin wrapper around ECharts (ADR 0007). `onSelectIndex` reports a click
 * anywhere in the column of an x-axis category, also in an empty one.
 * Series switched off in the legend stay off when the option changes.
 * The value axis can be zoomed (wheel on the axis or buttons) and moved
 * (drag); the zoom is kept per `label` when the option changes.
 */
export function EChart({
  option,
  label,
  onSelectIndex,
}: {
  option: EChartsCoreOption
  label: string
  onSelectIndex?: (index: number) => void
}) {
  const container = useRef<HTMLDivElement>(null)
  const chart = useRef<ECharts>(null)
  // By series name; also remembers series that are missing in the current option.
  const legendSelection = useRef<Record<string, boolean>>({})
  const axis = useRef<HTMLDivElement>(null)
  // Visible value range by label; missing or null = everything.
  const zooms = useRef<Record<string, ValueRange | null>>({})
  const [zoomed, setZoomed] = useState<Record<string, boolean>>({})
  // Value range without zoom, for the current data and legend selection.
  const fullRange = useRef<ValueRange>(null)
  const currentLabel = useRef(label)
  const dragY = useRef(0)

  /** Puts the zoom area over the axis labels, whose width depends on the values. */
  const placeAxis = useCallback(() => {
    const bounds = chart.current && gridBounds(chart.current)
    if (axis.current !== null && bounds !== null) {
      axis.current.style.top = `${String(bounds.top)}px`
      axis.current.style.width = `${String(bounds.left)}px`
      axis.current.style.height = `${String(bounds.bottom - bounds.top)}px`
    }
    return bounds
  }, [])

  /** Measures the full value range, then applies the zoom again. */
  const refreshAxis = useCallback(() => {
    const instance = chart.current
    if (instance === null) {
      return
    }
    const zoom = zooms.current[currentLabel.current] ?? null
    if (zoom !== null) {
      setValueRange(instance, null)
    }
    const bounds = placeAxis()
    fullRange.current = bounds && {
      min: instance.convertFromPixel({ yAxisIndex: 0 }, bounds.bottom),
      max: instance.convertFromPixel({ yAxisIndex: 0 }, bounds.top),
    }
    if (zoom !== null) {
      setValueRange(instance, zoom)
      placeAxis()
    }
  }, [placeAxis])

  const changeZoom = useCallback(
    (change: (visible: ValueRange, full: ValueRange) => ValueRange | null) => {
      const instance = chart.current
      const full = fullRange.current
      if (instance === null || full === null || full.max <= full.min) {
        return
      }
      const key = currentLabel.current
      const next = change(zooms.current[key] ?? full, full)
      zooms.current[key] = next
      setZoomed((previous) => ({ ...previous, [key]: next !== null }))
      setValueRange(instance, next)
      placeAxis()
    },
    [placeAxis],
  )

  useEffect(() => {
    if (container.current === null) {
      return
    }
    const instance = init(container.current, undefined, { renderer: 'svg' })
    chart.current = instance
    instance.on('legendselectchanged', (event) => {
      const { selected } = event as { selected: Record<string, boolean> }
      legendSelection.current = { ...legendSelection.current, ...selected }
      refreshAxis()
    })
    const observer = new ResizeObserver(() => {
      instance.resize()
      refreshAxis()
    })
    observer.observe(container.current)
    return () => {
      observer.disconnect()
      instance.dispose()
      chart.current = null
    }
  }, [refreshAxis])

  useEffect(() => {
    // notMerge drops series that no longer exist, but also resets the legend.
    chart.current?.setOption(option, { notMerge: true })
    if (option.legend !== undefined) {
      chart.current?.setOption({ legend: { selected: legendSelection.current } })
    }
    currentLabel.current = label
    refreshAxis()
  }, [option, label, refreshAxis])

  useEffect(() => {
    const area = axis.current
    if (area === null) {
      return
    }
    // Not via onWheel: React's listener is passive and could not stop the page scrolling.
    const handleWheel = (event: WheelEvent) => {
      event.preventDefault()
      const { top, height } = area.getBoundingClientRect()
      const position = (event.clientY - top) / height
      const pixels = event.deltaMode === WheelEvent.DOM_DELTA_PIXEL ? 1 : 30
      const step = Math.max(-150, Math.min(150, event.deltaY * pixels))
      changeZoom((visible, full) =>
        zoomRange(
          visible,
          full,
          Math.exp(step * 0.002),
          visible.max - position * (visible.max - visible.min),
        ),
      )
    }
    area.addEventListener('wheel', handleWheel, { passive: false })
    return () => {
      area.removeEventListener('wheel', handleWheel)
    }
  }, [changeZoom])

  useEffect(() => {
    const instance = chart.current
    if (instance === null || onSelectIndex === undefined) {
      return
    }
    const handleClick = (event: { offsetX: number; offsetY: number }) => {
      const point = [event.offsetX, event.offsetY]
      if (!instance.containPixel('grid', point)) {
        return
      }
      const [index] = instance.convertFromPixel('grid', point)
      onSelectIndex(Math.round(index))
    }
    instance.getZr().on('click', handleClick)
    return () => {
      if (!instance.isDisposed()) {
        instance.getZr().off('click', handleClick)
      }
    }
  }, [onSelectIndex])

  const isZoomed = zoomed[label] ?? false
  const zoomBy = (factor: number) => {
    changeZoom((visible, full) => zoomRange(visible, full, factor, defaultAnchor(visible)))
  }
  const resetZoom = () => {
    changeZoom(() => null)
  }

  return (
    <>
      <div className="chart-frame">
        <div ref={container} className="chart" role="img" aria-label={label} />
        <div
          ref={axis}
          className="chart-axis"
          aria-hidden="true"
          title="Mausrad: zoomen, Ziehen: verschieben, Doppelklick: zurücksetzen"
          onPointerDown={(event) => {
            if (event.button === 0) {
              event.currentTarget.setPointerCapture(event.pointerId)
              dragY.current = event.clientY
            }
          }}
          onPointerMove={(event) => {
            if (event.currentTarget.hasPointerCapture(event.pointerId)) {
              const { height } = event.currentTarget.getBoundingClientRect()
              const moved = event.clientY - dragY.current
              dragY.current = event.clientY
              changeZoom((visible, full) =>
                panRange(visible, full, (moved / height) * (visible.max - visible.min)),
              )
            }
          }}
          onDoubleClick={resetZoom}
        />
      </div>
      <div className="chart-zoom" role="group" aria-label="Zoom der y-Achse">
        <span className="hint">y-Achse</span>
        <button
          type="button"
          aria-label="y-Achse vergrößern"
          onClick={() => {
            zoomBy(1 / BUTTON_ZOOM)
          }}
        >
          +
        </button>
        <button
          type="button"
          aria-label="y-Achse verkleinern"
          disabled={!isZoomed}
          onClick={() => {
            zoomBy(BUTTON_ZOOM)
          }}
        >
          −
        </button>
        <button type="button" disabled={!isZoomed} onClick={resetZoom}>
          Zurücksetzen
        </button>
      </div>
    </>
  )
}
