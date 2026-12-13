import { stocks } from '../engine/presets';
import { $ } from './dom';
import { emit, on, state } from './state';

const SWATCH_COLOR = /^#[0-9a-fA-F]{6}$/;
let activeDecade = 'all';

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

function syncSelection(): void {
  for (const card of $('stock-cards').querySelectorAll<HTMLElement>('.stock-card')) {
    const selected = card.dataset.stock === state.options.stock;
    card.classList.toggle('is-selected', selected);
    card.setAttribute('aria-checked', String(selected));
  }
}

function syncDecadeFilter(): void {
  for (const pill of $('decade-filter').querySelectorAll<HTMLElement>('.pill-btn')) {
    const active = pill.dataset.decade === activeDecade;
    pill.classList.toggle('is-active', active);
    pill.setAttribute('aria-checked', String(active));
  }
  for (const card of $('stock-cards').querySelectorAll<HTMLElement>('.stock-card')) {
    card.hidden = activeDecade !== 'all' && card.dataset.decade !== activeDecade;
  }
}

/** Shows every stock again, as Reset Defaults does so the default stock cannot stay hidden. */
export function showAllDecades(): void {
  activeDecade = 'all';
  syncDecadeFilter();
}

export function initStocks(): void {
  const cards = stocks.map((preset) => {
    const card = element('button', 'stock-card');
    card.type = 'button';
    card.setAttribute('role', 'radio');
    card.dataset.stock = preset.stock;
    card.dataset.decade = preset.decade;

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
    card.append(swatch, body);
    card.addEventListener('click', () => {
      if (state.options.stock === preset.stock) return;
      state.options.stock = preset.stock;
      emit('options');
    });
    return card;
  });
  $('stock-cards').replaceChildren(...cards);

  const decades = ['all', ...new Set(stocks.map((preset) => preset.decade))];
  $('decade-filter').replaceChildren(
    ...decades.map((decade) => {
      const pill = element('button', 'pill-btn', decade === 'all' ? 'All' : decade);
      pill.type = 'button';
      pill.setAttribute('role', 'radio');
      pill.dataset.decade = decade;
      pill.addEventListener('click', () => {
        activeDecade = decade;
        syncDecadeFilter();
      });
      return pill;
    }),
  );
  on('options', syncSelection);
  syncSelection();
  syncDecadeFilter();
}
