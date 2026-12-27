import type { SeriesInfo } from './api';
import { capital, el } from './dom';

/** A search box with a list under it. It takes the same space for three things or three hundred. */
export function createPicker(input: HTMLInputElement, list: HTMLElement, onPick: (id: string) => void) {
  let options: SeriesInfo[] = [];
  let shown: SeriesInfo[] = [];
  let selected = '';
  let active = -1;

  const isOpen = () => !list.hidden;

  function setActive(index: number): void {
    list.children[active]?.classList.remove('active');
    active = index;
    const row = shown[index] && list.children[index];
    if (!row) return input.removeAttribute('aria-activedescendant');
    row.classList.add('active');
    row.scrollIntoView({ block: 'nearest' });
    input.setAttribute('aria-activedescendant', row.id);
  }

  function open(search: string): void {
    const typed = search.trim().toLowerCase();
    const words = typed.split(/\s+/);
    // The full name counts too, so "socks" finds undergarments.
    shown = options.filter((s) => words.every((w) => `${s.label} ${s.name}`.toLowerCase().includes(w)));
    // Names that start with what was typed come first.
    const rank = (s: SeriesInfo) => Number(!s.label.toLowerCase().startsWith(typed));
    shown.sort((x, y) => rank(x) - rank(y));
    active = -1;
    list.replaceChildren(
      ...shown.map((s, i) => {
        const row = el('li', [el('span', [capital(s.label)]), el('small', [s.name])], {
          id: `option-${i}`,
          role: 'option',
          'aria-selected': String(s.id === selected),
        });
        row.addEventListener('click', () => pick(s));
        return row;
      }),
    );
    if (!shown.length) list.append(el('li', [`Nothing here matches “${search.trim()}” yet.`], { class: 'empty' }));
    list.hidden = false;
    input.setAttribute('aria-expanded', 'true');
    setActive(search ? 0 : shown.findIndex((s) => s.id === selected));
  }

  /** Close, and put the current choice back in the box. */
  function close(): void {
    list.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
    const current = options.find((s) => s.id === selected);
    input.value = current?.label ?? ''; // it finishes the sentence "Nifty 50 vs. …"
  }

  function pick(series: SeriesInfo): void {
    const changed = series.id !== selected;
    selected = series.id;
    close();
    if (changed) onPick(series.id);
  }

  const browse = () => {
    if (isOpen()) return;
    open('');
    input.select();
  };
  input.addEventListener('click', browse);
  input.addEventListener('input', () => open(input.value));
  input.addEventListener('blur', close);
  // Tapping blank space on a phone doesn't always take focus away, so don't rely on blur alone.
  document.addEventListener('pointerdown', (event) => {
    if (isOpen() && !input.parentElement!.contains(event.target as Node)) close();
  }, true);
  // Keep focus in the box while clicking or scrolling the list.
  list.addEventListener('mousedown', (event) => event.preventDefault());
  input.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (!isOpen()) return browse();
      const step = event.key === 'ArrowDown' ? 1 : -1;
      if (shown.length) setActive(active < 0 && step < 0 ? shown.length - 1 : (active + step + shown.length) % shown.length);
    } else if (event.key === 'Enter' && isOpen() && shown[active]) {
      event.preventDefault();
      pick(shown[active]);
    } else if (event.key === 'Tab' && isOpen()) {
      close();
    } else if (event.key === 'Escape' && isOpen()) {
      close();
      input.select();
    }
  });

  return {
    setOptions(all: SeriesInfo[]): void {
      options = [...all].sort((x, y) => x.label.replace(/^the /, '').localeCompare(y.label.replace(/^the /, '')));
    },
    select(id: string): void {
      selected = id;
      if (!isOpen()) close();
    },
  };
}
