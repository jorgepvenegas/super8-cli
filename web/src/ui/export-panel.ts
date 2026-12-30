import { chooseSaveTarget } from '../engine/save';
import { renderVideo } from '../engine/render';
import { $, clearError, errorText, isAbort, showError } from './dom';
import { canRender, emit, on, state } from './state';

type StatusKind = 'idle' | 'running' | 'completed' | 'failed';

let controller: AbortController | null = null;
let objectUrl: string | null = null;

function setStatus(kind: StatusKind, badge: string, text: string, percent = ''): void {
  $('render-status-badge').className = `status-badge status-${kind}`;
  $('render-status-badge').textContent = badge;
  const status = $('render-status-text');
  // Only touch the live region when the message itself changes; the percent is aria-hidden.
  if (status.textContent !== text) status.textContent = text;
  $('render-percent').textContent = percent;
}

const outputName = () => `${state.clip?.file.name.replace(/\.[^.]+$/, '') || 'video'}_super8.mp4`;

function reset(message = 'Ready to export the full Super 8 MP4.'): void {
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = null;
  $('download-mp4-btn').hidden = true;
  $('download-mp4-btn').removeAttribute('href');
  $('export-progress').hidden = true;
  $('export-progress').removeAttribute('aria-valuetext');
  $('audio-note').textContent = '';
  $('export-filename').textContent = state.clip ? `Output: ${outputName()}` : 'Output: —';
  setStatus('idle', 'Idle', message);
}

function sync(): void {
  $<HTMLButtonElement>('render-full-btn').disabled = !canRender();
  $('cancel-export-btn').hidden = controller === null;
}

async function start(): Promise<void> {
  const clip = state.clip;
  if (!clip || !canRender()) return;
  clearError();
  reset();
  const name = outputName();
  const progress = $<HTMLProgressElement>('export-progress');
  const abort = new AbortController();
  let sink;
  try {
    sink = await chooseSaveTarget(name);
  } catch (error) {
    if (!isAbort(error)) showError(`Could not open the save dialog: ${errorText(error)}`);
    else setStatus('idle', 'Idle', 'Export cancelled: no file was chosen.');
    return;
  }
  const renderButton = $<HTMLButtonElement>('render-full-btn');
  const cancelButton = $<HTMLButtonElement>('cancel-export-btn');
  const moveFocusToCancel = document.activeElement === renderButton || focusNeedsHomeOnBody();
  controller = abort;
  state.busy = true;
  emit('busy');
  if (moveFocusToCancel) cancelButton.focus();
  progress.value = 0;
  progress.hidden = false;
  progress.setAttribute('aria-valuetext', '0%');
  setStatus('running', 'Running', 'Starting the export…');
  try {
    const { blob, audioNote } = await renderVideo(
      clip.file,
      state.options,
      ({ phase, fraction }) => {
        if (phase === 'audio') {
          setStatus('running', 'Running', 'Preparing the audio…');
        } else if (phase === 'video') {
          const percent = Math.round(fraction * 100);
          progress.value = fraction;
          progress.setAttribute('aria-valuetext', `${percent}%`);
          setStatus('running', 'Running', 'Rendering', ` ${percent}%`);
        } else {
          setStatus('running', 'Running', 'Finishing the MP4…');
        }
      },
      abort.signal,
      sink,
    );
    progress.value = 1;
    progress.setAttribute('aria-valuetext', '100%');
    $('audio-note').textContent = audioNote ?? '';
    if (blob) {
      objectUrl = URL.createObjectURL(blob);
      const link = $<HTMLAnchorElement>('download-mp4-btn');
      link.href = objectUrl;
      link.download = name;
      link.hidden = false;
      setStatus('completed', 'Done', `Ready to download ${name}.`);
    } else {
      setStatus('completed', 'Done', 'Saved to the file you chose.');
    }
  } catch (error) {
    progress.hidden = true;
    if (isAbort(error)) {
      setStatus('idle', 'Cancelled', 'Export cancelled. Nothing was saved.');
    } else {
      setStatus('failed', 'Failed', 'The export failed.');
      showError(`Could not export: ${errorText(error)}`);
    }
  } finally {
    const returnFocus = cancelButton.contains(document.activeElement) || focusNeedsHomeOnBody();
    controller = null;
    state.busy = false;
    emit('busy');
    if (returnFocus) {
      const download = $<HTMLAnchorElement>('download-mp4-btn');
      if (download.hidden) renderButton.focus();
      else download.focus();
    }
  }
}

/** True when focus fell back to the document because a focused button became disabled. */
function focusNeedsHomeOnBody(): boolean {
  return document.activeElement === document.body || document.activeElement === null;
}

export function initExportPanel(): void {
  $('render-full-btn').addEventListener('click', () => void start());
  $('cancel-export-btn').addEventListener('click', () => controller?.abort());
  on('busy', sync);
  on('clip', () => {
    reset();
    sync();
  });
  on('options', () => {
    if (!state.busy && !$('download-mp4-btn').hidden)
      reset('Settings changed. Export again for a new MP4.');
  });
  reset();
  sync();
}
