import { stocks } from '../engine/presets';
import { $ } from './dom';
import { emit, on, state } from './state';

const SWATCH_COLOR = /^#[0-9a-fA-F]{6}$/;
let activeDecade = 'all';
let query = '';

function element<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className: string,
  text?: string,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function syncCardTabStops(): void {
  const cards = [...$('stock-cards').querySelectorAll<HTMLElement>('.stock-card')];
  const visible = cards.filter((card) => !card.hidden);
  const target = visible.find((card) => card.getAttribute('aria-checked') === 'true') ?? visible[0];
  for (const card of cards) card.tabIndex = card === target ? 0 : -1;
}

function syncSelection(): void {
  for (const card of $('stock-cards').querySelectorAll<HTMLElement>('.stock-card')) {
    const selected = card.dataset.stock === state.options.stock;
    card.classList.toggle('is-selected', selected);
    card.setAttribute('aria-checked', String(selected));
  }
  syncCardTabStops();
  const preset = stocks.find((item) => item.stock === state.options.stock);
  $('selected-stock-label').textContent = preset ? `${preset.name} · ${preset.decade}` : '';
}

function syncCardVisibility(): void {
  const cards = [...$('stock-cards').querySelectorAll<HTMLElement>('.stock-card')];
  const needle = query.trim().toLowerCase();
  let visible = 0;
  for (const card of cards) {
    const matchesSearch = needle === '' || (card.dataset.search ?? '').includes(needle);
    const matchesDecade = activeDecade === 'all' || card.dataset.decade === activeDecade;
    card.hidden = !(matchesSearch && matchesDecade);
    if (!card.hidden) visible += 1;
  }
  $('stock-empty').hidden = visible > 0;
  syncCardTabStops();
}

function syncDecadeFilter(): void {
  const pills = [...$('decade-filter').querySelectorAll<HTMLElement>('.pill-btn')];
  const activePill = pills.find((pill) => pill.dataset.decade === activeDecade);
  for (const pill of pills) {
    const active = pill === activePill;
    pill.classList.toggle('is-active', active);
    pill.setAttribute('aria-checked', String(active));
    pill.tabIndex = active ? 0 : -1;
  }
  syncCardVisibility();
}

/** Arrow/Home/End navigation shared by the two radio groups. */
function moveRadio(
  items: HTMLElement[],
  current: HTMLElement,
  event: KeyboardEvent,
  activate: (item: HTMLElement) => void,
): void {
  const steps: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };
  const step = steps[event.key];
  if (step === undefined && event.key !== 'Home' && event.key !== 'End') return;
  const index = items.indexOf(current);
  if (index < 0 || items.length === 0) return;
  event.preventDefault();
  const next =
    event.key === 'Home'
      ? 0
      : event.key === 'End'
        ? items.length - 1
        : (index + step + items.length) % items.length;
  const target = items[next];
  if (!target) return;
  target.focus();
  activate(target);
}

function selectStock(stock: string): void {
  if (state.options.stock === stock) return;
  state.options.stock = stock;
  emit('options');
}

/** Shows every stock again, as Reset Defaults does so the default stock cannot stay hidden. */
export function showAllDecades(): void {
  activeDecade = 'all';
  query = '';
  $<HTMLInputElement>('stock-search').value = '';
  syncDecadeFilter();
}

export function initStocks(): void {
  const cards = stocks.map((preset) => {
    const card = element('button', 'stock-card');
    card.type = 'button';
    card.setAttribute('role', 'radio');
    card.dataset.stock = preset.stock;
    card.dataset.decade = preset.decade;
    card.dataset.search = [
      preset.stock,
      preset.name,
      preset.description,
      preset.decade,
      preset.monochrome ? 'b&w black and white monochrome' : 'color',
    ]
      .join(' ')
      .toLowerCase();

    const swatch = element('span', 'stock-swatch');
    swatch.setAttribute('aria-hidden', 'true');
    if (
      preset.swatch_colors.length === 3 &&
      preset.swatch_colors.every((color) => SWATCH_COLOR.test(color))
    ) {
      const [top, middle, bottom] = preset.swatch_colors;
      swatch.style.background = `linear-gradient(180deg, ${top} 0%, ${middle} 55%, ${bottom} 100%)`;
    }
    const header = element('span', 'stock-card-header');
    header.append(
      element('span', 'stock-card-name', preset.name),
      element('span', 'stock-card-tag', preset.monochrome ? 'B&W' : 'Color'),
      element('span', 'stock-card-decade', preset.decade),
    );
    const body = element('span', 'stock-card-body');
    body.append(header, element('span', 'stock-card-desc', preset.description));
    const check = element('span', 'stock-card-check', '✓');
    check.setAttribute('aria-hidden', 'true');
    card.append(swatch, body, check);
    card.addEventListener('click', () => selectStock(preset.stock));
    return card;
  });
  $('stock-cards').replaceChildren(...cards);
  $('stock-cards').addEventListener('keydown', (event) => {
    const card = (event.target as HTMLElement).closest<HTMLElement>('.stock-card');
    if (!card) return;
    const visible = cards.filter((item) => !item.hidden);
    moveRadio(visible, card, event, (target) => {
      selectStock((target as HTMLElement).dataset.stock ?? '');
    });
  });

  const decades = ['all', ...new Set(stocks.map((preset) => preset.decade))];
  const pills = decades.map((decade) => {
    const pill = element('button', 'pill-btn', decade === 'all' ? 'All' : decade);
    pill.type = 'button';
    pill.setAttribute('role', 'radio');
    pill.dataset.decade = decade;
    pill.addEventListener('click', () => {
      activeDecade = decade;
      syncDecadeFilter();
    });
    return pill;
  });
  $('decade-filter').replaceChildren(...pills);
  $('decade-filter').addEventListener('keydown', (event) => {
    const pill = (event.target as HTMLElement).closest<HTMLElement>('.pill-btn');
    if (!pill) return;
    moveRadio(pills, pill, event, (target) => {
      activeDecade = (target as HTMLElement).dataset.decade ?? 'all';
      syncDecadeFilter();
    });
  });

  const search = $<HTMLInputElement>('stock-search');
  search.addEventListener('input', () => {
    query = search.value;
    // A fresh search spans every decade so a previous filter cannot hide matches.
    if (query.trim() !== '' && activeDecade !== 'all') {
      activeDecade = 'all';
      syncDecadeFilter();
    } else {
      syncCardVisibility();
    }
  });
  search.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || search.value === '') return;
    event.preventDefault();
    search.value = '';
    query = '';
    syncCardVisibility();
  });

  on('options', syncSelection);
  syncSelection();
  syncDecadeFilter();
}
