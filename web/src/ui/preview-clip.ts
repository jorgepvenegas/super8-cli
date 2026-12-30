import { renderVideo, type RenderOptions } from '../engine/render';
import { $, clamp, clearError, errorText, isAbort, showError } from './dom';
import { canRender, emit, on, state } from './state';

const DURATION = { min: 0.5, max: 15, initial: 4 };

let objectUrl: string | null = null;
/** Look settings of the rendered preview; null when nothing has been rendered. */
let renderedKey: string | null = null;

function lookKey(options: RenderOptions): string {
  const { stock, resolution, aspect, fps, grain, border, wear, spliceFlash, audio } = options;
  return JSON.stringify({
    stock,
    resolution,
    aspect,
    fps,
    grain,
    border,
    wear,
    spliceFlash,
    audio,
  });
}

/** Largest start that leaves at least one 0.1 s step inside the clip. */
function maxPreviewStart(): number {
  const duration = state.clip?.info.duration ?? 0;
  return Math.max(0, Number((duration - 0.1).toFixed(1)));
}

function reset(message = ''): void {
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = null;
  renderedKey = null;
  const video = $<HTMLVideoElement>('preview-video');
  video.pause();
  video.removeAttribute('src');
  video.hidden = true;
  $('preview-clip-empty').hidden = false;
  $('preview-clip-meta').textContent = message;
  $('preview-clip-percent').textContent = '';
  $('download-preview').hidden = true;
}

function updateDurationReadout(): void {
  const duration = $<HTMLInputElement>('preview-duration');
  const seconds = Number(duration.value).toFixed(1);
  $('preview-duration-readout').textContent = `${seconds}s`;
  duration.setAttribute('aria-valuetext', `${seconds} seconds`);
}

function syncDurationBounds(): void {
  const duration = $<HTMLInputElement>('preview-duration');
  const clipDuration = state.clip?.info.duration ?? DURATION.max;
  const max = Math.max(DURATION.min, Math.min(DURATION.max, clipDuration));
  duration.max = String(max);
  if (Number(duration.value) > max) duration.value = String(max);
  updateDurationReadout();
}

function sync(): void {
  $<HTMLButtonElement>('render-preview-btn').disabled = !canRender();
}

async function render(): Promise<void> {
  const clip = state.clip;
  if (!clip || !canRender()) return;
  const startInput = $<HTMLInputElement>('preview-start');
  const start = clamp(Number(startInput.value) || 0, 0, maxPreviewStart());
  startInput.value = start.toFixed(1);
  const seconds = Number($<HTMLInputElement>('preview-duration').value);
  const options: RenderOptions = {
    ...state.options,
    previewStart: start,
    previewSeconds: seconds,
  };
  const key = lookKey(options);
  const meta = $('preview-clip-meta');
  const percent = $('preview-clip-percent');
  const button = $<HTMLButtonElement>('render-preview-btn');
  const focusWasOnButton = document.activeElement === button;
  // The button disables while busy, which would drop focus to the document body.
  if (focusWasOnButton) meta.focus();
  let lastText = '';
  const setText = (text: string) => {
    if (text === lastText) return;
    lastText = text;
    meta.textContent = text;
  };
  clearError();
  state.busy = true;
  emit('busy');
  button.textContent = 'Rendering Preview…';
  percent.textContent = '';
  setText('Rendering the preview clip…');
  try {
    const { blob, audioNote } = await renderVideo(clip.file, options, ({ phase, fraction }) => {
      if (phase === 'video') {
        setText('Rendering the preview clip…');
        percent.textContent = ` ${Math.round(fraction * 100)}%`;
      } else {
        percent.textContent = '';
        setText(phase === 'audio' ? 'Preparing audio…' : 'Finishing the preview clip…');
      }
    });
    if (key !== lookKey(state.options)) {
      reset('Settings changed while rendering. Render a new preview to match the current look.');
      return;
    }
    reset();
    objectUrl = URL.createObjectURL(blob!);
    renderedKey = key;
    const video = $<HTMLVideoElement>('preview-video');
    video.src = objectUrl;
    video.hidden = false;
    $('preview-clip-empty').hidden = true;
    $<HTMLAnchorElement>('download-preview').href = objectUrl;
    $('download-preview').hidden = false;
    meta.textContent = `Preview ready: ${seconds.toFixed(1)} s from ${start.toFixed(1)} s.${audioNote ? ` ${audioNote}` : ''}`;
  } catch (error) {
    meta.textContent = '';
    percent.textContent = '';
    if (!isAbort(error)) showError(`Could not render the preview clip: ${errorText(error)}`);
  } finally {
    state.busy = false;
    emit('busy');
    button.textContent = 'Render Preview Clip';
    // Only take focus back if it is still where this function left it.
    if (focusWasOnButton && document.activeElement === meta) button.focus();
  }
}

export function initPreviewClip(): void {
  const duration = $<HTMLInputElement>('preview-duration');
  duration.min = String(DURATION.min);
  duration.value = String(DURATION.initial);
  duration.addEventListener('input', updateDurationReadout);
  syncDurationBounds();

  const startInput = $<HTMLInputElement>('preview-start');
  startInput.addEventListener('change', () => {
    const value = clamp(Number(startInput.value) || 0, 0, maxPreviewStart());
    startInput.value = value.toFixed(1);
  });
  $('sync-preview-start-btn').addEventListener('click', () => {
    startInput.value = clamp(state.timestamp, 0, maxPreviewStart()).toFixed(1);
  });
  $('render-preview-btn').addEventListener('click', () => void render());

  on('clip', () => {
    reset();
    startInput.value = '0';
    startInput.max = maxPreviewStart().toFixed(1);
    syncDurationBounds();
    sync();
  });
  on('options', () => {
    if (state.busy || renderedKey === null || renderedKey === lookKey(state.options)) return;
    reset('Settings changed. Render a new preview to match the current look.');
  });
  on('busy', sync);
}
