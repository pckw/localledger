import { fireEvent, render, screen } from '@testing-library/react'
import { getInstanceByDom } from 'echarts/core'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { EChart } from './EChart'

function option(names: string[]) {
  return {
    animation: false,
    legend: { type: 'scroll' },
    xAxis: { type: 'category', data: ['Dez'] },
    yAxis: { type: 'value' },
    series: names.map((name) => ({ name, type: 'bar', data: [1] })),
  }
}

function chart() {
  const instance = getInstanceByDom(screen.getByRole('img'))
  if (instance === undefined) {
    throw new Error('no chart')
  }
  return instance
}

function legend() {
  const { legend } = chart().getOption() as {
    legend: { type: string; selected: Record<string, boolean> }[]
  }
  return legend[0]
}

beforeEach(() => {
  // jsdom has no layout and no ResizeObserver.
  vi.spyOn(Element.prototype, 'clientWidth', 'get').mockReturnValue(600)
  vi.spyOn(Element.prototype, 'clientHeight', 'get').mockReturnValue(300)
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe = vi.fn()
      disconnect = vi.fn()
    },
  )
})

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

it('behält abgewählte Reihen bei neuen Daten, auch wenn sie zwischendurch fehlen', () => {
  const { rerender } = render(<EChart label="Test" option={option(['Wohnen', 'Freizeit'])} />)
  chart().dispatchAction({ type: 'legendToggleSelect', name: 'Wohnen' })
  expect(legend().selected.Wohnen).toBe(false)

  rerender(<EChart label="Test" option={option(['Wohnen', 'Freizeit', 'Urlaub'])} />)
  expect(legend().selected.Wohnen).toBe(false)
  expect(legend().selected.Freizeit).not.toBe(false)
  expect(legend().selected.Urlaub).not.toBe(false)
  expect(legend().type).toBe('scroll')

  rerender(<EChart label="Test" option={option(['Freizeit'])} />)
  chart().dispatchAction({ type: 'legendToggleSelect', name: 'Freizeit' })
  rerender(<EChart label="Test" option={option(['Wohnen', 'Freizeit'])} />)
  expect(legend().selected).toMatchObject({ Wohnen: false, Freizeit: false })

  chart().dispatchAction({ type: 'legendToggleSelect', name: 'Wohnen' })
  rerender(<EChart label="Test" option={option(['Wohnen', 'Freizeit'])} />)
  expect(legend().selected).toMatchObject({ Wohnen: true, Freizeit: false })
})

it('wendet abgewählte Reihen nicht auf Diagramme ohne Legende an', () => {
  const { rerender } = render(<EChart label="Test" option={option(['Auto'])} />)
  chart().dispatchAction({ type: 'legendToggleSelect', name: 'Auto' })
  rerender(<EChart label="Test" option={{ ...option(['Auto']), legend: undefined }} />)
  expect((chart().getOption() as { legend?: unknown[] }).legend ?? []).toHaveLength(0)
})

function valueAxis() {
  const { yAxis } = chart().getOption() as { yAxis: { min: number | null; max: number | null }[] }
  return yAxis[0]
}

it('zoomt die y-Achse, behält den Ausschnitt je Darstellung und setzt ihn zurück', () => {
  const { rerender } = render(<EChart label="A" option={option(['Wohnen'])} />)
  const reset = screen.getByRole('button', { name: 'Zurücksetzen' })
  expect(reset).toHaveProperty('disabled', true)

  fireEvent.click(screen.getByRole('button', { name: 'y-Achse vergrößern' }))
  const zoomed = valueAxis().max
  expect(zoomed).toBeCloseTo(1 / 1.5, 1)

  // New data and a legend click keep the zoom.
  rerender(<EChart label="A" option={option(['Wohnen', 'Freizeit'])} />)
  expect(valueAxis().max).toBe(zoomed)
  chart().dispatchAction({ type: 'legendToggleSelect', name: 'Wohnen' })
  expect(valueAxis().max).toBe(zoomed)
  expect(legend().selected.Wohnen).toBe(false)

  // Another chart has its own zoom.
  rerender(<EChart label="B" option={option(['Wohnen'])} />)
  expect(valueAxis().max ?? null).toBeNull()
  expect(reset).toHaveProperty('disabled', true)
  rerender(<EChart label="A" option={option(['Wohnen'])} />)
  expect(valueAxis().max).toBe(zoomed)

  fireEvent.click(reset)
  expect(valueAxis().max ?? null).toBeNull()
  expect(reset).toHaveProperty('disabled', true)
})
