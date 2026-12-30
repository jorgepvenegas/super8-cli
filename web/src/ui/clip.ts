import { outputSize } from '../engine/framing';
import { createPreview } from '../engine/preview';
import { probeClip } from '../engine/probe';
import { $, clearError, errorText, formatTime, showError } from './dom';
import { emit, on, state } from './state';

function populateSummary(): void {
  const { clip } = state;
  if (!clip) {
    $('clip-summary').hidden = true;
    return;
  }
  const { geometry, fps, duration, hasAudio } = clip.info;
  $('clip-filename').textContent = clip.file.name;
  $('clip-filename').title = clip.file.name;
  $('clip-resolution').textContent = `${geometry.width}×${geometry.height}`;
  $('clip-fps').textContent = `${fps.toFixed(fps % 1 === 0 ? 0 : 2)} fps`;
  $('clip-duration').textContent = formatTime(duration);
  $('clip-audio').textContent = hasAudio ? 'Audio' : 'No audio';
  $('clip-summary').hidden = false;
}

function populateOutputSize(): void {
  if (!state.clip) return;
  const [width, height] = outputSize(
    state.options.resolution,
    state.options.aspect,
    state.clip.info.geometry,
  );
  $('output-dimensions').textContent = `Out ${width}×${height}`;
}

export async function loadFile(file: File): Promise<void> {
  if (state.busy) {
    showError('Wait for the render to finish, or cancel it, before replacing the clip.');
    return;
  }
  clearError();
  const status = $('upload-status');
  status.textContent = `Reading ${file.name}…`;
  status.hidden = false;
  try {
    const info = await probeClip(file);
    const preview = await createPreview(file);
    state.clip?.preview.dispose();
    state.clip = { file, info, preview };
    state.timestamp = 0;
    $('upload-section').hidden = true;
    $('studio-workspace').hidden = false;
    emit('clip');
    // The upload section that held focus is now hidden; land on the active preview tab.
    $('tab-still').focus();
  } catch (error) {
    showError(`Could not load ${file.name}: ${errorText(error)}`);
    $('choose-file-btn').focus();
  } finally {
    status.hidden = true;
    $<HTMLInputElement>('file-input').value = '';
  }
}

function clearClip(): void {
  if (state.busy) return;
  state.clip?.preview.dispose();
  state.clip = null;
  state.timestamp = 0;
  $('studio-workspace').hidden = true;
  $('upload-section').hidden = false;
  setDragging(false);
  clearError();
  emit('clip');
  $('choose-file-btn').focus();
}

function hasFiles(event: DragEvent): boolean {
  return (
    Boolean(event.dataTransfer && event.dataTransfer.files.length > 0) ||
    Boolean(event.dataTransfer?.types.includes('Files'))
  );
}

function setDragging(active: boolean): void {
  const hasClip = state.clip !== null;
  $('upload-dropzone').classList.toggle('is-dragover', active && !hasClip);
  $('studio-workspace').classList.toggle('is-dragover', active && hasClip);
  $('drop-overlay').hidden = !(active && hasClip);
}

function wireDropTarget(): void {
  let depth = 0;
  document.addEventListener('dragenter', (event) => {
    if (!hasFiles(event)) return;
    event.preventDefault();
    depth += 1;
    setDragging(true);
  });
  document.addEventListener('dragover', (event) => {
    if (!hasFiles(event)) return;
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
  });
  document.addEventListener('dragleave', () => {
    if (depth === 0) return;
    depth = Math.max(0, depth - 1);
    if (depth === 0) setDragging(false);
  });
  document.addEventListener('drop', (event) => {
    if (!hasFiles(event)) return;
    event.preventDefault();
    depth = 0;
    setDragging(false);
    const dropped = event.dataTransfer?.files[0];
    if (dropped) void loadFile(dropped);
  });
}

function syncClipActions(): void {
  $<HTMLButtonElement>('replace-clip-btn').disabled = state.busy;
  $<HTMLButtonElement>('clear-clip-btn').disabled = state.busy;
}

export function initClip(): void {
  const fileInput = $<HTMLInputElement>('file-input');
  const dropzone = $('upload-dropzone');
  $('choose-file-btn').addEventListener('click', (event) => {
    event.stopPropagation();
    fileInput.click();
  });
  $('replace-clip-btn').addEventListener('click', () => fileInput.click());
  $('clear-clip-btn').addEventListener('click', clearClip);
  dropzone.addEventListener('click', () => fileInput.click());
  fileInput.addEventListener('change', () => {
    const selected = fileInput.files?.[0];
    if (selected) void loadFile(selected);
  });
  wireDropTarget();
  $('error-dismiss').addEventListener('click', clearError);

  on('clip', () => {
    populateSummary();
    populateOutputSize();
  });
  on('options', populateOutputSize);
  on('busy', syncClipActions);
  syncClipActions();
}
