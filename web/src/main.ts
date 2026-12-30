import './styles.css';
import { initDeployBadge } from './ui/deploy-badge';

/** Keeps the first file chosen or dropped before the studio is ready, so it is not lost. */
function captureEarlyFile(): { file: () => File | undefined; stop: () => void } {
  const input = document.getElementById('file-input') as HTMLInputElement;
  let early: File | undefined;
  const onChange = () => (early ??= input.files?.[0]);
  const onDragOver = (event: DragEvent) => {
    if (event.dataTransfer?.types.includes('Files')) event.preventDefault();
  };
  const onDrop = (event: DragEvent) => {
    // Without this the browser would navigate to the dropped file.
    const dropped = event.dataTransfer?.files[0];
    if (!dropped) return;
    event.preventDefault();
    early ??= dropped;
  };
  input.addEventListener('change', onChange);
  document.addEventListener('dragover', onDragOver);
  document.addEventListener('drop', onDrop);
  return {
    file: () => early,
    stop: () => {
      input.removeEventListener('change', onChange);
      document.removeEventListener('dragover', onDragOver);
      document.removeEventListener('drop', onDrop);
    },
  };
}

// The engine and studio load on demand so the first paint does not wait for them (L7).
async function start(): Promise<void> {
  initDeployBadge(__BUILD_TIME__);
  const capture = captureEarlyFile();
  const [{ findMissingFeatures }, { engine }, { mountStudio }] = await Promise.all([
    import('./engine/support'),
    import('./engine/presets'),
    import('./ui/studio'),
  ]);
  const [width, height] = engine.resolutions[engine.defaults.resolution];
  const missing = await findMissingFeatures(width, height);
  capture.stop();
  mountStudio(missing, capture.file());
}

void start();
