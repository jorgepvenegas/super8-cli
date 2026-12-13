import { findMissingFeatures } from './engine/support';
import { renderVideo } from './engine/render';
import { defaultStock, stocks } from './engine/presets';

const OUTPUT = { fps: 18, width: 960, height: 720 };

const fileInput = document.querySelector<HTMLInputElement>('#file')!;
const stockSelect = document.querySelector<HTMLSelectElement>('#stock')!;
const form = document.querySelector<HTMLFormElement>('#controls')!;
const renderButton = document.querySelector<HTMLButtonElement>('#render')!;
const progress = document.querySelector<HTMLElement>('#progress')!;
const download = document.querySelector<HTMLAnchorElement>('#download')!;
const unsupported = document.querySelector<HTMLElement>('#unsupported')!;

for (const preset of stocks) {
  stockSelect.add(new Option(`${preset.name} (${preset.decade})`, preset.stock));
}
stockSelect.value = defaultStock;

fileInput.addEventListener('change', () => {
  renderButton.disabled = fileInput.files?.length !== 1;
});

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const file = fileInput.files?.[0];
  if (!file) return;
  renderButton.disabled = true;
  download.hidden = true;
  try {
    const blob = await renderVideo(
      file,
      { stock: stockSelect.value, ...OUTPUT },
      (fraction) => (progress.textContent = `Rendering ${Math.round(fraction * 100)}%`),
    );
    if (download.href) URL.revokeObjectURL(download.href);
    download.href = URL.createObjectURL(blob);
    download.download = 'super8.mp4';
    download.hidden = false;
    progress.textContent = 'Done';
  } catch (error) {
    progress.textContent = `Render failed: ${error instanceof Error ? error.message : error}`;
  } finally {
    renderButton.disabled = false;
  }
});

findMissingFeatures(OUTPUT.width, OUTPUT.height).then((missing) => {
  if (missing.length === 0) return;
  unsupported.textContent = `This browser cannot render locally. Missing: ${missing.join(', ')}.`;
  unsupported.hidden = false;
  renderButton.remove();
  fileInput.disabled = true;
});
