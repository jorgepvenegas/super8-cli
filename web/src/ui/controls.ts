import { defaultStock, engine, stocks } from '../engine/presets';
import { defaultRenderOptions, type RenderOptions } from '../engine/render';
import { $, clamp } from './dom';
import { emit, on, state } from './state';
import { showAllDecades } from './stocks';

const LABELS: Record<string, string> = {
  crop: '4:3 Center Crop',
  pillarbox: '4:3 Pillarbox',
  original: 'Keep Original',
  none: 'None',
  start: 'Start of Clip',
  end: 'End of Clip',
  both: 'Start & End',
  vintage: 'Vintage Magnetic Stripe',
  silent: 'Silent Film',
  keep: 'Keep Original Audio',
};

const FPS_LIMITS = { min: 1, max: 120 };
const STORAGE_KEY = 'super8-studio-options-v1';

const includesMode = (modes: readonly string[], value: unknown): value is string =>
  typeof value === 'string' && modes.includes(value);

/** Applies the last saved settings, ignoring anything missing or out of range. */
function restoreOptions(): void {
  let saved: Record<string, unknown>;
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null');
    if (!parsed || typeof parsed !== 'object') return;
    saved = parsed as Record<string, unknown>;
  } catch {
    return;
  }
  const { options } = state;
  if (typeof saved.stock === 'string' && stocks.some((item) => item.stock === saved.stock))
    options.stock = saved.stock;
  if (
    typeof saved.resolution === 'string' &&
    Object.prototype.hasOwnProperty.call(engine.resolutions, saved.resolution)
  )
    options.resolution = saved.resolution;
  if (includesMode(engine.aspect_modes, saved.aspect))
    options.aspect = saved.aspect as RenderOptions['aspect'];
  if (typeof saved.fps === 'number' && Number.isFinite(saved.fps))
    options.fps = clamp(Math.round(saved.fps), FPS_LIMITS.min, FPS_LIMITS.max);
  for (const [key, [min, max]] of [
    ['grain', engine.ranges.grain],
    ['wear', engine.ranges.wear],
  ] as const) {
    const value = saved[key];
    if (typeof value === 'number' && Number.isFinite(value)) options[key] = clamp(value, min, max);
  }
  if (typeof saved.border === 'boolean') options.border = saved.border;
  if (includesMode(engine.splice_flash_modes, saved.spliceFlash))
    options.spliceFlash = saved.spliceFlash as RenderOptions['spliceFlash'];
  if (includesMode(engine.audio_modes, saved.audio))
    options.audio = saved.audio as RenderOptions['audio'];
}

function persistOptions(): void {
  const { stock, resolution, aspect, fps, grain, border, wear, spliceFlash, audio } = state.options;
  try {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ stock, resolution, aspect, fps, grain, border, wear, spliceFlash, audio }),
    );
  } catch {
    // Storage may be blocked; the studio still works for this session.
  }
}

const fillSelect = (id: string, options: [string, string][]) =>
  $<HTMLSelectElement>(id).replaceChildren(
    ...options.map(([value, label]) => new Option(label, value)),
  );

function syncControls(): void {
  const { options } = state;
  $<HTMLInputElement>('fps-input').value = String(options.fps);
  for (const button of document.querySelectorAll<HTMLElement>('[data-fps-preset]')) {
    const active = Number(button.dataset.fpsPreset) === options.fps;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-pressed', String(active));
  }
  const grain = $<HTMLInputElement>('grain-slider');
  grain.value = String(options.grain);
  grain.setAttribute('aria-valuetext', options.grain.toFixed(2));
  $('grain-value').textContent = options.grain.toFixed(2);
  const wear = $<HTMLInputElement>('wear-slider');
  wear.value = String(options.wear);
  wear.setAttribute('aria-valuetext', options.wear.toFixed(2));
  $('wear-value').textContent = options.wear.toFixed(2);
  $<HTMLSelectElement>('splice-flash-select').value = options.spliceFlash;
  $<HTMLSelectElement>('resolution-select').value = options.resolution;
  $<HTMLSelectElement>('aspect-select').value = options.aspect;
  $<HTMLInputElement>('border-toggle').checked = options.border;
  $<HTMLSelectElement>('audio-select').value = options.audio;
}

export function initControls(): void {
  restoreOptions();
  fillSelect(
    'resolution-select',
    Object.entries(engine.resolutions).map(([name, [w, h]]) => [name, `${name} (${w}×${h})`]),
  );
  const labelled = (modes: string[]): [string, string][] =>
    modes.map((mode) => [mode, `${LABELS[mode] ?? mode} (${mode})`]);
  fillSelect('aspect-select', labelled(engine.aspect_modes));
  fillSelect('splice-flash-select', labelled(engine.splice_flash_modes));
  fillSelect('audio-select', labelled(engine.audio_modes));
  for (const [id, [min, max]] of [
    ['grain-slider', engine.ranges.grain],
    ['wear-slider', engine.ranges.wear],
  ] as const) {
    const slider = $<HTMLInputElement>(id);
    slider.min = String(min);
    slider.max = String(max);
  }

  const bind = (id: string, event: string, apply: () => void) =>
    $(id).addEventListener(event, () => {
      apply();
      emit('options');
    });
  bind('fps-input', 'change', () => {
    const parsed = Math.round(Number($<HTMLInputElement>('fps-input').value));
    state.options.fps = Number.isFinite(parsed)
      ? clamp(parsed, FPS_LIMITS.min, FPS_LIMITS.max)
      : defaultRenderOptions(defaultStock).fps;
  });
  bind('grain-slider', 'input', () => {
    state.options.grain = Number($<HTMLInputElement>('grain-slider').value);
  });
  bind('wear-slider', 'input', () => {
    state.options.wear = Number($<HTMLInputElement>('wear-slider').value);
  });
  bind('splice-flash-select', 'change', () => {
    state.options.spliceFlash = $<HTMLSelectElement>('splice-flash-select')
      .value as typeof state.options.spliceFlash;
  });
  bind('resolution-select', 'change', () => {
    state.options.resolution = $<HTMLSelectElement>('resolution-select').value;
  });
  bind('aspect-select', 'change', () => {
    state.options.aspect = $<HTMLSelectElement>('aspect-select')
      .value as typeof state.options.aspect;
  });
  bind('border-toggle', 'change', () => {
    state.options.border = $<HTMLInputElement>('border-toggle').checked;
  });
  bind('audio-select', 'change', () => {
    state.options.audio = $<HTMLSelectElement>('audio-select').value as typeof state.options.audio;
  });
  for (const button of document.querySelectorAll<HTMLElement>('[data-fps-preset]')) {
    button.addEventListener('click', () => {
      state.options.fps = Number(button.dataset.fpsPreset);
      emit('options');
    });
  }
  $('reset-defaults-btn').addEventListener('click', () => {
    state.options = defaultRenderOptions(defaultStock);
    showAllDecades();
    emit('options');
  });

  on('options', () => {
    persistOptions();
    syncControls();
  });
  on('clip', () => {
    $('audio-hint').hidden = state.clip === null || state.clip.info.hasAudio;
  });
  // Restored settings must reach the stock cards and every other options listener.
  emit('options');
}
