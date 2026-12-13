import { findMissingFeatures } from './engine/support';
import { defaultRenderOptions, renderVideo, type RenderOptions } from './engine/render';
import {
  defaultStock,
  engine,
  stocks,
  type AspectMode,
  type AudioMode,
  type SpliceFlashMode,
} from './engine/presets';

const query = <T extends HTMLElement>(selector: string) => document.querySelector<T>(selector)!;
const fileInput = query<HTMLInputElement>('#file');
const stockSelect = query<HTMLSelectElement>('#stock');
const resolutionSelect = query<HTMLSelectElement>('#resolution');
const aspectSelect = query<HTMLSelectElement>('#aspect');
const fpsInput = query<HTMLInputElement>('#fps');
const grainInput = query<HTMLInputElement>('#grain');
const wearInput = query<HTMLInputElement>('#wear');
const spliceFlashSelect = query<HTMLSelectElement>('#splice-flash');
const audioSelect = query<HTMLSelectElement>('#audio');
const borderInput = query<HTMLInputElement>('#border');
const previewStartInput = query<HTMLInputElement>('#preview-start');
const previewSecondsInput = query<HTMLInputElement>('#preview-seconds');
const form = query<HTMLFormElement>('#controls');
const renderButton = query<HTMLButtonElement>('#render');
const progress = query<HTMLElement>('#progress');
const audioNote = query<HTMLElement>('#audio-note');
const download = query<HTMLAnchorElement>('#download');
const unsupported = query<HTMLElement>('#unsupported');

for (const preset of stocks) {
  stockSelect.add(new Option(`${preset.name} (${preset.decade})`, preset.stock));
}
for (const name of Object.keys(engine.resolutions)) resolutionSelect.add(new Option(name));
for (const mode of engine.aspect_modes) aspectSelect.add(new Option(mode));
for (const mode of engine.audio_modes) audioSelect.add(new Option(mode));
for (const mode of engine.splice_flash_modes) spliceFlashSelect.add(new Option(mode));

const defaults = defaultRenderOptions(defaultStock);
stockSelect.value = defaults.stock;
resolutionSelect.value = defaults.resolution;
aspectSelect.value = defaults.aspect;
fpsInput.value = String(defaults.fps);
grainInput.value = String(defaults.grain);
wearInput.value = String(defaults.wear);
spliceFlashSelect.value = defaults.spliceFlash;
audioSelect.value = defaults.audio;
borderInput.checked = defaults.border;
previewStartInput.value = String(defaults.previewStart);
previewSecondsInput.value = defaults.previewSeconds === null ? '' : String(defaults.previewSeconds);

function readOptions(): RenderOptions {
  return {
    stock: stockSelect.value,
    resolution: resolutionSelect.value,
    aspect: aspectSelect.value as AspectMode,
    fps: Number(fpsInput.value),
    grain: Number(grainInput.value),
    border: borderInput.checked,
    wear: Number(wearInput.value),
    spliceFlash: spliceFlashSelect.value as SpliceFlashMode,
    previewStart: Number(previewStartInput.value),
    previewSeconds: previewSecondsInput.value === '' ? null : Number(previewSecondsInput.value),
    audio: audioSelect.value as AudioMode,
  };
}

fileInput.addEventListener('change', () => {
  renderButton.disabled = fileInput.files?.length !== 1;
});

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const file = fileInput.files?.[0];
  if (!file) return;
  renderButton.disabled = true;
  download.hidden = true;
  audioNote.textContent = '';
  try {
    const { blob, audioNote: note } = await renderVideo(
      file,
      readOptions(),
      (fraction) => (progress.textContent = `Rendering ${Math.round(fraction * 100)}%`),
    );
    if (download.href) URL.revokeObjectURL(download.href);
    download.href = URL.createObjectURL(blob);
    download.download = 'super8.mp4';
    download.hidden = false;
    audioNote.textContent = note ?? '';
    progress.textContent = 'Done';
  } catch (error) {
    progress.textContent = `Render failed: ${error instanceof Error ? error.message : error}`;
  } finally {
    renderButton.disabled = false;
  }
});

const [defaultWidth, defaultHeight] = engine.resolutions[defaults.resolution];
findMissingFeatures(defaultWidth, defaultHeight).then((missing) => {
  if (missing.length === 0) return;
  unsupported.textContent = `This browser cannot render locally. Missing: ${missing.join(', ')}.`;
  unsupported.hidden = false;
  renderButton.remove();
  fileInput.disabled = true;
});
