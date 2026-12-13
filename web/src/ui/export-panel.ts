import { chooseSaveTarget } from '../engine/save';
import { renderVideo } from '../engine/render';
import { $, clearError, errorText, isAbort, showError } from './dom';
import { canRender, emit, on, state } from './state';

type StatusKind = 'idle' | 'running' | 'completed' | 'failed';

let controller: AbortController | null = null;
let objectUrl: string | null = null;

function setStatus(kind: StatusKind, badge: string, text: string): void {
  $('render-status-badge').className = `status-badge status-${kind}`;
  $('render-status-badge').textContent = badge;
  $('render-status-text').textContent = text;
}

const outputName = () => `${state.clip?.file.name.replace(/\.[^.]+$/, '') || 'video'}_super8.mp4`;

function reset(message = 'Ready to export the full Super 8 MP4.'): void {
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = null;
  $('download-mp4-btn').hidden = true;
  $('download-mp4-btn').removeAttribute('href');
  $('export-progress').hidden = true;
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
  controller = abort;
  state.busy = true;
  emit('busy');
  progress.value = 0;
  progress.hidden = false;
  setStatus('running', 'Running', 'Starting the export…');
  try {
    const { blob, audioNote } = await renderVideo(
      clip.file,
      state.options,
      ({ phase, fraction }) => {
        if (phase === 'audio') setStatus('running', 'Running', 'Preparing the audio…');
        else if (phase === 'video') {
          progress.value = fraction;
          setStatus('running', 'Running', `Rendering ${Math.round(fraction * 100)}%`);
        } else setStatus('running', 'Running', 'Finishing the MP4…');
      },
      abort.signal,
      sink,
    );
    progress.value = 1;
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
    controller = null;
    state.busy = false;
    emit('busy');
  }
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
