import { getPreset } from '../engine/presets';
import { $, clamp, clearError, errorText, formatTime, showError } from './dom';
import { emit, on, state } from './state';

const DEBOUNCE_MS = 80;

let timer: number | undefined;
let requestSeq = 0;
let previewPanelVisible = true;

function paint(id: string, bitmap: ImageBitmap, label: string): void {
  const canvas = $<HTMLCanvasElement>(id);
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  canvas.getContext('2d')!.drawImage(bitmap, 0, 0);
  canvas.setAttribute('aria-label', label);
  bitmap.close();
}

function paintMiniFrame(): void {
  const styled = $<HTMLCanvasElement>('styled-frame');
  const mini = $<HTMLCanvasElement>('mini-frame');
  if (styled.width === 0 || styled.height === 0) return;
  const height = 104;
  const width = Math.max(1, Math.round(height * (styled.width / styled.height)));
  if (mini.width !== width || mini.height !== height) {
    mini.width = width;
    mini.height = height;
  }
  mini.getContext('2d')?.drawImage(styled, 0, 0, width, height);
  const name = getPreset(state.options.stock).name;
  $('mini-stock').textContent = name;
  $('mini-preview').setAttribute('aria-label', `Back to preview, current look: ${name}`);
}

function updateMiniPreview(): void {
  const show =
    window.matchMedia('(max-width: 980px)').matches &&
    state.clip !== null &&
    !$('panel-still').hidden &&
    $('still-stage').classList.contains('is-ready') &&
    !previewPanelVisible;
  $('mini-preview').hidden = !show;
}

async function refresh(): Promise<void> {
  const clip = state.clip;
  if (!clip) return;
  const seq = ++requestSeq;
  const loading = $('still-loading');
  // Keep fast scrubs from flashing and re-announcing the loading status.
  const showLoading = window.setTimeout(() => {
    if (seq === requestSeq) loading.hidden = false;
  }, 150);
  try {
    const frames = await clip.preview.frameAt(state.timestamp, state.options);
    if (!frames) return; // a newer request replaced this one
    if (seq !== requestSeq || state.clip !== clip) {
      frames.styled.close();
      frames.original.close();
      return;
    }
    const at = formatTime(state.timestamp);
    paint('styled-frame', frames.styled, `Super 8 styled video frame at ${at}`);
    paint('original-frame', frames.original, `Original video frame at ${at}`);
    paintMiniFrame();
    $('still-stage').classList.add('is-ready');
    $('still-empty-note').hidden = true;
    updateMiniPreview();
    clearError();
  } catch (error) {
    showError(`Could not draw the preview frame: ${errorText(error)}`);
  } finally {
    window.clearTimeout(showLoading);
    if (seq === requestSeq) loading.hidden = true;
  }
}

function schedule(): void {
  if (!state.clip) return;
  window.clearTimeout(timer);
  timer = window.setTimeout(() => void refresh(), DEBOUNCE_MS);
}

function updateTimestampReadout(): void {
  const duration = state.clip?.info.duration ?? 0;
  $('timestamp-readout').textContent = `${formatTime(state.timestamp)} / ${formatTime(duration)}`;
  $('timestamp-slider').setAttribute(
    'aria-valuetext',
    `${formatTime(state.timestamp)} of ${formatTime(duration)}`,
  );
}

function setSplit(percent: number): void {
  const clamped = Math.round(clamp(percent, 0, 100));
  $('still-stage').style.setProperty('--split', `${clamped}%`);
  const slider = $<HTMLInputElement>('split-slider');
  slider.value = String(clamped);
  slider.setAttribute('aria-valuetext', `${clamped}%`);
  $('split-readout').textContent = `${clamped}%`;
}

function wireSplitDrag(): void {
  const stage = $('still-stage');
  let activePointer: number | null = null;
  const moveTo = (clientX: number) => {
    const rect = stage.getBoundingClientRect();
    if (rect.width > 0) setSplit(((clientX - rect.left) / rect.width) * 100);
  };
  stage.addEventListener('pointerdown', (event) => {
    if (!stage.classList.contains('is-ready')) return;
    activePointer = event.pointerId;
    stage.setPointerCapture(event.pointerId);
    moveTo(event.clientX);
  });
  stage.addEventListener('pointermove', (event) => {
    if (activePointer === event.pointerId) moveTo(event.clientX);
  });
  const end = (event: PointerEvent) => {
    if (activePointer === event.pointerId) activePointer = null;
  };
  stage.addEventListener('pointerup', end);
  stage.addEventListener('pointercancel', end);
}

function switchTab(name: 'still' | 'clip'): void {
  const isStill = name === 'still';
  for (const [id, active] of [
    ['tab-still', isStill],
    ['tab-clip', !isStill],
  ] as const) {
    const tab = $(id);
    tab.classList.toggle('is-active', active);
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
  }
  $('panel-still').hidden = !isStill;
  $('panel-clip').hidden = isStill;
  updateMiniPreview();
}

function wireTabs(): void {
  const tabs = [
    ['tab-still', 'still'],
    ['tab-clip', 'clip'],
  ] as const;
  for (const [id, name] of tabs) {
    $(id).addEventListener('click', () => switchTab(name));
    $(id).addEventListener('keydown', (event) => {
      const index = tabs.findIndex(([tabId]) => tabId === id);
      const next =
        event.key === 'ArrowRight'
          ? (index + 1) % tabs.length
          : event.key === 'ArrowLeft'
            ? (index - 1 + tabs.length) % tabs.length
            : event.key === 'Home'
              ? 0
              : event.key === 'End'
                ? tabs.length - 1
                : null;
      if (next === null) return;
      event.preventDefault();
      const [nextId, nextName] = tabs[next]!;
      switchTab(nextName);
      $(nextId).focus();
    });
  }
}

export function initStill(): void {
  wireSplitDrag();
  setSplit(50);
  wireTabs();
  $('mini-preview').addEventListener('click', () => {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    document
      .querySelector('.viewport-panel')
      ?.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
    $('tab-still').focus({ preventScroll: true });
  });
  new IntersectionObserver((entries) => {
    const entry = entries[0];
    if (!entry) return;
    previewPanelVisible = entry.isIntersecting;
    updateMiniPreview();
  }).observe(document.querySelector('.viewport-panel')!);
  updateMiniPreview();
  $<HTMLInputElement>('split-slider').addEventListener('input', (event) =>
    setSplit(Number((event.target as HTMLInputElement).value)),
  );
  $<HTMLInputElement>('timestamp-slider').addEventListener('input', (event) => {
    state.timestamp = Math.max(0, Number((event.target as HTMLInputElement).value) || 0);
    emit('timestamp');
  });

  on('timestamp', () => {
    updateTimestampReadout();
    schedule();
  });
  on('options', schedule);
  on('clip', () => {
    requestSeq += 1;
    const slider = $<HTMLInputElement>('timestamp-slider');
    const duration = state.clip?.info.duration ?? 0;
    slider.max = duration.toFixed(2);
    slider.step = duration < 10 ? '0.05' : '0.1';
    slider.value = '0';
    slider.disabled = duration <= 0;
    $('still-stage').classList.remove('is-ready');
    $('still-empty-note').hidden = false;
    $('still-loading').hidden = true;
    updateTimestampReadout();
    updateMiniPreview();
    schedule();
  });
}
