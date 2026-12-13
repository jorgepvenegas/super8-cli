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
  clearError();
  state.busy = true;
  emit('busy');
  $<HTMLButtonElement>('render-preview-btn').textContent = 'Rendering Preview…';
  meta.textContent = 'Rendering the preview clip…';
  try {
    const { blob, audioNote } = await renderVideo(
      clip.file,
      { ...state.options, previewStart: start, previewSeconds: seconds },
      ({ phase, fraction }) => {
        meta.textContent =
          phase === 'video'
            ? `Rendering the preview clip… ${Math.round(fraction * 100)}%`
            : phase === 'audio'
              ? 'Preparing audio…'
              : 'Finishing the preview clip…';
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
    if (!isAbort(error)) showError(`Could not render the preview clip: ${errorText(error)}`);
  } finally {
    state.busy = false;
    emit('busy');
    $<HTMLButtonElement>('render-preview-btn').textContent = 'Render Preview Clip';
  }
}

export function initPreviewClip(): void {
  const duration = $<HTMLInputElement>('preview-duration');
  duration.min = String(DURATION.min);
  duration.max = String(DURATION.max);
  duration.value = String(DURATION.initial);
  const readout = () =>
    ($('preview-duration-readout').textContent = `${Number(duration.value).toFixed(1)}s`);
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
