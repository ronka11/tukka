import '@fontsource-variable/anek-latin';
import '@fontsource/kalam/700.css';
import { fetchComparison, fetchSeries, RANGES, type Comparison, type Range } from './api';
import { drawChart, formatValue, indexed, monthLabel, saveImage, type View } from './chart';
import { $, capital, el } from './dom';
import { createPicker } from './picker';

const UNDERGARMENTS = 'mospi-3-1-01-1-1-08-x';
const VIEWS: Record<View, string> = { overlap: 'Overlap', index: 'Start at 100' };

const STAMPS: Record<string, string> = {
  linked: 'Not a tukka',
  lookalike: 'Total tukka',
  unrelated: 'Not even a tukka',
};

const saveButton = $('save') as HTMLButtonElement;
const numbersButton = $('numbers') as HTMLButtonElement;

const query = new URLSearchParams(location.search);
const pick = <T extends string>(value: string | null, allowed: readonly T[], fallback: T) =>
  allowed.find((v) => v === value) ?? fallback;

const state = {
  b: query.get('b') ?? UNDERGARMENTS,
  range: pick(query.get('range'), RANGES, '5y') as Range,
  view: pick(query.get('view'), Object.keys(VIEWS) as View[], 'overlap') as View,
};
const picker = createPicker($('picker') as HTMLInputElement, $('picker-list'), (id) => {
  state.b = id;
  void load();
});
let data: Comparison | undefined;
let request: AbortController | undefined;

function drawButtons(): void {
  const button = (label: string, pressed: boolean, onClick: () => void) => {
    const node = el('button', [label], { type: 'button', 'aria-pressed': String(pressed) });
    node.addEventListener('click', onClick);
    return node;
  };
  const rebuild = (parent: HTMLElement, nodes: HTMLElement[]) => {
    const focused = [...parent.children].indexOf(document.activeElement as Element);
    parent.replaceChildren(...nodes);
    nodes[focused]?.focus();
  };
  picker.select(state.b);
  rebuild(
    $('ranges'),
    RANGES.map((r) => button(r === 'max' ? 'All' : r.toUpperCase(), r === state.range, () => { state.range = r; void load(); })),
  );
  rebuild(
    $('views'),
    (Object.keys(VIEWS) as View[]).map((v) => button(VIEWS[v], v === state.view, () => { state.view = v; render(); })),
  );
  history.replaceState(null, '', `?${new URLSearchParams(state)}`);
}

/** Fill the legend for one month: the hovered one, or the latest. */
function showMonth(hovered: number | null): void {
  if (!data) return;
  const overlap = state.view === 'overlap';
  const points = overlap ? data.points : indexed(data.points);
  const point = points[hovered ?? points.length - 1];
  const row = (key: 'a' | 'b', side: string) =>
    el('li', [
      el('span', [], { class: `key ${key}` }),
      capital(data![key].label),
      el('strong', [formatValue(point[key])]),
      el('small', [overlap ? `${data![key].unit.split(',')[0]}, ${side} axis` : 'first month = 100']),
    ]);
  $('legend').replaceChildren(row('a', 'left'), row('b', 'right'), el('li', [monthLabel(point.month)], { class: 'month' }));
}

function render(): void {
  drawButtons();
  if (!data) return;
  const { a, b, points, verdict } = data;
  const overlap = state.view === 'overlap';

  $('first').textContent = a.label;
  document.title = `${a.label} vs. ${b.label} | tukka`;

  $('note').textContent = overlap
    ? 'Each line has its own scale, stretched to fit. That can make almost anything look related, so try “Start at 100” for a fair view.'
    : `Both lines start at 100 and share one scale. Green shading means ${a.label} is ahead, red means it is behind.`;
  if (points.some((p) => p.a === null || p.b === null)) {
    $('note').textContent += ' A break in a line means the source has no data for those months.';
  }

  $('plot').hidden = false;
  saveButton.disabled = numbersButton.disabled = false;
  showMonth(null);
  drawChart(
    $('chart'),
    overlap ? points : indexed(points),
    state.view,
    `Line chart of ${a.name} and ${b.name}, monthly. The Numbers button shows the same data as a table.`,
    showMonth,
  );

  // The number, then a line from −1 to +1 with a dot at its place.
  const score = (value: number | null) =>
    value === null
      ? ['n/a']
      : [
          `${value < 0 ? '−' : '+'}${Math.abs(value).toFixed(2)}`,
          el('span', [], { class: 'scale', style: `--at: ${((value + 1) / 2) * 100}%`, 'aria-hidden': 'true' }),
        ];
  $('stamp').textContent = STAMPS[verdict.kind] ?? 'Hard to say';
  $('joke').textContent = verdict.joke;
  $('fact').textContent = verdict.fact;
  $('level').replaceChildren(...score(data.level_correlation));
  $('change').replaceChildren(...score(data.change_correlation));

  $('table').replaceChildren(
    el('thead', [el('tr', ['Month', a.label, b.label].map((h) => el('th', [h], { scope: 'col' })))]),
    el('tbody', [...points].reverse().map((p) =>
      el('tr', [monthLabel(p.month), formatValue(p.a), formatValue(p.b)].map((v) => el('td', [v]))))),
  );

  const source = (key: 'a' | 'b') => {
    const s = data![key];
    return [
      `${s.name}: `,
      el('a', [s.source], { href: s.source_url, target: '_blank', rel: 'noreferrer' }),
      `, ${s.unit}, data to ${monthLabel(s.last_month)}. `,
    ];
  };
  $('sources').replaceChildren(
    ...source('a'),
    ...source('b'),
    'Chart drawn with ',
    el('a', ['OpenAlgo Charts'], { href: 'https://openalgo.in/charts', target: '_blank', rel: 'noreferrer' }),
    '.',
  );
  $('result').hidden = false;
}

async function load(): Promise<void> {
  request?.abort();
  const mine = (request = new AbortController());
  drawButtons();
  $('card').setAttribute('aria-busy', 'true');
  $('error').hidden = true;
  try {
    data = await fetchComparison(state.b, state.range, mine.signal);
    render();
  } catch (error) {
    if (mine.signal.aborted) return; // a newer click replaced this request
    data = undefined;
    $('plot').hidden = $('result').hidden = true;
    saveButton.disabled = numbersButton.disabled = true;
    $('note').textContent = '';
    $('sources').replaceChildren();
    $('error').hidden = false;
    $('error').textContent =
      error instanceof TypeError ? 'Could not reach the server. Is the backend running?' : (error as Error).message;
  }
  if (request === mine) $('card').setAttribute('aria-busy', 'false');
}

saveButton.addEventListener('click', () => saveImage(`tukka - ${data?.a.label} vs. ${data?.b.label}.png`));

numbersButton.addEventListener('click', () => {
  const table = $('table-wrap');
  table.hidden = !table.hidden;
  numbersButton.setAttribute('aria-pressed', String(!table.hidden));
});

function setTheme(theme: string): void {
  document.documentElement.dataset.theme = theme;
  $('theme').textContent = theme === 'dark' ? 'Light mode' : 'Dark mode';
  render(); // the chart is a canvas, so it needs redrawing in the new colours
}
$('theme').addEventListener('click', () => {
  const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  localStorage.setItem('theme', theme);
  setTheme(theme);
});
// Follow the device until the visitor picks a theme here.
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (event) => {
  if (!localStorage.getItem('theme')) setTheme(event.matches ? 'dark' : 'light');
});
setTheme(document.documentElement.dataset.theme!);

void load();
// If this fails, load() already reports that the server is unreachable.
fetchSeries()
  .then((all) => {
    picker.setOptions(all.filter((s) => s.id !== 'nifty50'));
    picker.select(state.b);
  })
  .catch(() => {});
