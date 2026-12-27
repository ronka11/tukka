import { createChart, darkTheme, IndicatorFill, type Chart, type SeriesDataItem } from 'openalgo-charts';
import type { Point } from './api';

export type View = 'overlap' | 'index';

const css = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const toSeconds = (month: string) => Date.parse(`${month}-01T00:00:00Z`) / 1000;

export const monthLabel = (month: string) =>
  new Date(`${month}-01T00:00:00Z`).toLocaleDateString('en-IN', { month: 'short', year: 'numeric', timeZone: 'UTC' });

export const formatValue = (value: number | null) =>
  value === null ? 'No data' : value.toLocaleString('en-IN', { maximumFractionDigits: value >= 1000 ? 0 : 1 });

/** Rescale both series so the first month they share is 100. */
export function indexed(points: Point[]): Point[] {
  const base = points.find((p) => p.a !== null && p.b !== null);
  if (!base) return points;
  const scale = (v: number | null, from: number | null) => (v === null || !from ? null : (v / from) * 100);
  return points.map((p) => ({ month: p.month, a: scale(p.a, base.a), b: scale(p.b, base.b) }));
}

const items = (points: Point[], key: 'a' | 'b'): SeriesDataItem[] =>
  points.map((p) => {
    const value = p[key];
    // A month without a value keeps its place, so both lines stay in step.
    return value === null ? { time: toSeconds(p.month) } : { time: toSeconds(p.month), value };
  });

function theme() {
  return {
    ...darkTheme,
    background: css('--page'),
    grid: css('--grid'),
    axisText: css('--ink-2'),
    axisLine: css('--edge'),
    crosshair: css('--ink-2'),
    areaTopColor: css('--series-a-fill'),
    areaBottomColor: 'transparent',
    // The first series' value tag is coloured by direction by default; match its line instead.
    lastPriceUp: css('--series-a'),
    lastPriceDown: css('--series-a'),
    lastPriceText: css('--page'),
  };
}

let chart: Chart | undefined;

export const saveImage = (filename: string) => chart?.downloadScreenshot(filename);

/** `points` are the values to plot. `onHover` gets the index of the month under the pointer. */
export function drawChart(
  container: HTMLElement,
  points: Point[],
  view: View,
  ariaLabel: string,
  onHover: (index: number | null) => void,
): void {
  chart?.destroy();
  const overlap = view === 'overlap';
  const drawn = (chart = createChart(container, {
    theme: theme(),
    timezone: 'UTC',
    timeFormatter: (seconds, mark) => {
      const month = new Date(seconds * 1000).toISOString().slice(0, 7);
      // Labels are centred, so one this close to the edge would be cut off.
      if (mark && points.findIndex((p) => p.month === month) < points.length * 0.04) return '';
      return mark === 'year' ? month.slice(0, 4) : monthLabel(month);
    },
    crosshairSnapToBar: true,
    timeNavigator: false,
    branding: false, // it covered the start of the lines; the page footer credits the library
    ariaLabel,
  }));

  const priceFormat = { type: 'custom' as const, formatter: formatValue };
  drawn
    .addSeries(overlap ? 'area' : 'line', {
      priceScaleId: overlap ? 'left' : 'right',
      priceFormat,
      style: { lineWidth: 2, color: css('--series-a'), priceLineVisible: false },
    })
    .setData(items(points, 'a'));
  drawn
    .addSeries('line', {
      priceScaleId: 'right',
      priceFormat,
      style: { lineWidth: 2, color: css('--series-b'), priceLineVisible: false },
    })
    .setData(items(points, 'b'));

  if (!overlap) {
    // Only a shared scale makes "who is ahead" meaningful, so only this view shades it.
    const lead = new IndicatorFill({ colorUp: css('--up'), colorDown: css('--down'), opacity: 0.16 });
    lead.setPoints(points.map((p, index) => ({ index, a: p.a, b: p.b })));
    drawn.addPrimitive(lead);
  }

  drawn.setGridOptions({ vertLines: false });
  drawn.fitContent();

  drawn.on('crosshair:move', ({ time }) => {
    const index = time === null ? -1 : points.findIndex((p) => toSeconds(p.month) === time);
    onHover(index < 0 ? null : index);
  });
}
