import { renderVideo } from '../engine/render';
import { $, clamp, clearError, errorText, isAbort, showError } from './dom';
import { canRender, emit, on, state } from './state';

const DURATION = { min: 0.5, max: 15, initial: 4 };

let objectUrl: string | null = null;

function reset(): void {
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = null;
  const video = $<HTMLVideoElement>('preview-video');
  video.pause();
  video.removeAttribute('src');
  video.hidden = true;
  $('preview-clip-empty').hidden = false;
  $('preview-clip-meta').textContent = '';
  $('preview-clip-percent').textContent = '';
  $('download-preview').hidden = true;
}

function sync(): void {
  $<HTMLButtonElement>('render-preview-btn').disabled = !canRender();
}

async function render(): Promise<void> {
  const clip = state.clip;
  if (!clip || !canRender()) return;
  const start = clamp(
    Number($<HTMLInputElement>('preview-start').value) || 0,
    0,
    clip.info.duration,
  );
  const seconds = Number($<HTMLInputElement>('preview-duration').value);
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
    const { blob, audioNote } = await renderVideo(
      clip.file,
      { ...state.options, previewStart: start, previewSeconds: seconds },
      ({ phase, fraction }) => {
        if (phase === 'video') {
          setText('Rendering the preview clip…');
          percent.textContent = ` ${Math.round(fraction * 100)}%`;
        } else {
          percent.textContent = '';
          setText(phase === 'audio' ? 'Preparing audio…' : 'Finishing the preview clip…');
        }
      },
    );
    reset();
    objectUrl = URL.createObjectURL(blob!);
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
  duration.max = String(DURATION.max);
  duration.value = String(DURATION.initial);
  const readout = () => {
    const seconds = Number(duration.value).toFixed(1);
    $('preview-duration-readout').textContent = `${seconds}s`;
    duration.setAttribute('aria-valuetext', `${seconds} seconds`);
  };
  duration.addEventListener('input', readout);
  readout();
  $('sync-preview-start-btn').addEventListener('click', () => {
    $<HTMLInputElement>('preview-start').value = state.timestamp.toFixed(1);
  });
  $('render-preview-btn').addEventListener('click', () => void render());

  on('clip', () => {
    reset();
    $<HTMLInputElement>('preview-start').value = '0';
    $<HTMLInputElement>('preview-start').max = (state.clip?.info.duration ?? 0).toFixed(1);
    sync();
  });
  on('busy', sync);
}
