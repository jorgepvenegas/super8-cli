import { $, clamp, clearError, errorText, formatTime, showError } from './dom';
import { emit, on, state } from './state';

const DEBOUNCE_MS = 80;

let timer: number | undefined;
let requestSeq = 0;

function paint(id: string, bitmap: ImageBitmap): void {
  const canvas = $<HTMLCanvasElement>(id);
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  canvas.getContext('2d')!.drawImage(bitmap, 0, 0);
  bitmap.close();
}

async function refresh(): Promise<void> {
  const clip = state.clip;
  if (!clip) return;
  const seq = ++requestSeq;
  $('still-loading').hidden = false;
  try {
    const frames = await clip.preview.frameAt(state.timestamp, state.options);
    if (!frames) return; // a newer request replaced this one
    if (seq !== requestSeq || state.clip !== clip) {
      frames.styled.close();
      frames.original.close();
      return;
    }
    paint('styled-frame', frames.styled);
    paint('original-frame', frames.original);
    $('still-stage').classList.add('is-ready');
    $('still-empty-note').hidden = true;
    clearError();
  } catch (error) {
    showError(`Could not draw the preview frame: ${errorText(error)}`);
  } finally {
    if (seq === requestSeq) $('still-loading').hidden = true;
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
}

function setSplit(percent: number): void {
  const clamped = Math.round(clamp(percent, 0, 100));
  $('still-stage').style.setProperty('--split', `${clamped}%`);
  $<HTMLInputElement>('split-slider').value = String(clamped);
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
    $(id).classList.toggle('is-active', active);
    $(id).setAttribute('aria-selected', String(active));
  }
  $('panel-still').hidden = !isStill;
  $('panel-clip').hidden = isStill;
}

export function initStill(): void {
  wireSplitDrag();
  setSplit(50);
  $('tab-still').addEventListener('click', () => switchTab('still'));
  $('tab-clip').addEventListener('click', () => switchTab('clip'));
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
    schedule();
  });
}
