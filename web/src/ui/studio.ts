import { initClip, loadFile } from './clip';
import { initControls } from './controls';
import { $ } from './dom';
import { initExportPanel } from './export-panel';
import { initPreviewClip } from './preview-clip';
import { state } from './state';
import { initStill } from './still';
import { initStocks } from './stocks';

/**
 * `missing` names the browser features the export needs but this browser lacks; `early` is a file
 * the user chose before the studio finished loading.
 */
export function mountStudio(missing: string[], early?: File): void {
  state.missing = missing;
  initClip();
  initStocks();
  initControls();
  initStill();
  initPreviewClip();
  initExportPanel();
  if (missing.length > 0) {
    $('unsupported').textContent =
      `This browser cannot export locally. Missing: ${missing.join(', ')}. ` +
      'You can still browse stocks and preview frames where the browser allows it.';
    $('unsupported').hidden = false;
  }
  if (early) void loadFile(early);
}
