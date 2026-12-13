import { readFileSync, writeFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';
import { canvasHash, fixturePath, loadClip, probeVideo, removeSavePicker } from './probe';

const presets = JSON.parse(readFileSync('src/presets.json', 'utf8'));
const stocks: { stock: string; decade: string }[] = presets.stocks;

const styled = (page: Page) => canvasHash(page, 'styled-frame');
const original = (page: Page) => canvasHash(page, 'original-frame');

/** Waits for a preview frame whose styled pixels differ from `before`. */
async function styledChangesFrom(page: Page, before: string): Promise<string> {
  let now = before;
  await expect.poll(async () => (now = await styled(page)), { timeout: 15_000 }).not.toBe(before);
  return now;
}

/** Fails the test when the page starts a render or offers a file: preview must not export. */
function watchForExport(page: Page): () => Promise<void> {
  let downloads = 0;
  page.on('download', () => (downloads += 1));
  return async () => {
    expect(downloads).toBe(0);
    await expect(page.locator('#export-progress')).toBeHidden();
    await expect(page.locator('#download-mp4-btn')).toBeHidden();
    await expect(page.locator('#preview-video')).toBeHidden();
    await expect(page.locator('#render-status-badge')).toHaveText('Idle');
  };
}

test.describe('loading a clip', () => {
  test('choosing a file shows its metadata pills', async ({ page }) => {
    await removeSavePicker(page);
    await loadClip(page, 'av.mp4');
    const probe = probeVideo(fixturePath('av.mp4'));
    await expect(page.locator('#clip-filename')).toHaveText('av.mp4');
    await expect(page.locator('#clip-resolution')).toHaveText(`${probe.width}×${probe.height}`);
    await expect(page.locator('#clip-fps')).toHaveText('30 fps');
    await expect(page.locator('#clip-duration')).toHaveText('00:02.00');
    await expect(page.locator('#clip-audio')).toHaveText('Audio');
    await expect(page.locator('#output-dimensions')).toHaveText('Out 960×720');
  });

  test('a clip without audio is labelled so and the audio treatment hints at it', async ({
    page,
  }) => {
    await loadClip(page, 'chart.mp4');
    await expect(page.locator('#clip-audio')).toHaveText('No audio');
    await expect(page.locator('#audio-hint')).toBeVisible();
  });

  test('dropping a file loads it like choosing one', async ({ page }) => {
    await page.goto('/');
    await page.locator('.stock-card').first().waitFor({ state: 'attached' });
    const bytes = readFileSync(fixturePath('av.mp4')).toString('base64');
    const dataTransfer = await page.evaluateHandle(async (base64) => {
      const buffer = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
      const transfer = new DataTransfer();
      transfer.items.add(new File([buffer], 'dropped.mp4', { type: 'video/mp4' }));
      return transfer;
    }, bytes);
    await page.dispatchEvent('#upload-dropzone', 'drop', { dataTransfer });
    await expect(page.locator('#clip-filename')).toHaveText('dropped.mp4');
    await expect(page.locator('#clip-resolution')).toHaveText('640×480');
    await expect(page.locator('#still-stage.is-ready')).toBeVisible();
  });

  test('a file chosen before the studio has loaded is loaded once it is ready', async ({
    page,
  }) => {
    await page.route('**/assets/studio-*.js', async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 1500));
      await route.continue();
    });
    await page.goto('/');
    await expect(page.locator('.stock-card')).toHaveCount(0);
    await page.setInputFiles('#file-input', fixturePath('av.mp4'));
    await expect(page.locator('#clip-filename')).toHaveText('av.mp4');
    await expect(page.locator('#still-stage.is-ready')).toBeVisible();
  });

  test('a file dropped before the studio has loaded is loaded once it is ready', async ({
    page,
  }) => {
    await page.route('**/assets/studio-*.js', async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 1500));
      await route.continue();
    });
    await page.goto('/');
    await expect(page.locator('.stock-card')).toHaveCount(0);
    const bytes = readFileSync(fixturePath('av.mp4')).toString('base64');
    const dataTransfer = await page.evaluateHandle((base64) => {
      const buffer = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
      const transfer = new DataTransfer();
      transfer.items.add(new File([buffer], 'early-drop.mp4', { type: 'video/mp4' }));
      return transfer;
    }, bytes);
    await page.dispatchEvent('#upload-dropzone', 'drop', { dataTransfer });
    await expect(page.locator('#clip-filename')).toHaveText('early-drop.mp4');
    await expect(page.locator('#still-stage.is-ready')).toBeVisible();
  });

  test('a file that is not a video shows an error and stays on the start screen', async ({
    page,
  }) => {
    await page.goto('/');
    await page.locator('.stock-card').first().waitFor({ state: 'attached' });
    await page.setInputFiles('#file-input', {
      name: 'notes.mp4',
      mimeType: 'video/mp4',
      buffer: Buffer.from('this is not a video'),
    });
    await expect(page.locator('#error-banner')).toBeVisible();
    await expect(page.locator('#error-message')).toContainText('notes.mp4');
    await expect(page.locator('#upload-section')).toBeVisible();
  });
});

test.describe('the live preview', () => {
  test('the decade filter narrows the stock cards', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    await expect(page.locator('.stock-card:visible')).toHaveCount(stocks.length);
    const decade = stocks[0].decade;
    const inDecade = stocks.filter((s) => s.decade === decade).length;
    expect(inDecade).toBeLessThan(stocks.length);
    await page.locator(`#decade-filter [data-decade="${decade}"]`).click();
    await expect(page.locator('.stock-card:visible')).toHaveCount(inDecade);
    await page.locator('#decade-filter [data-decade="all"]').click();
    await expect(page.locator('.stock-card:visible')).toHaveCount(stocks.length);
  });

  test('selecting a stock changes the styled preview and leaves the original alone', async ({
    page,
  }) => {
    const done = watchForExport(page);
    await loadClip(page, 'gray.mp4');
    const [styledBefore, originalBefore] = [await styled(page), await original(page)];
    await page.locator('.stock-card[data-stock="velvia"]').click();
    await expect(page.locator('.stock-card.is-selected')).toHaveAttribute('data-stock', 'velvia');
    await styledChangesFrom(page, styledBefore);
    expect(await original(page)).toBe(originalBefore);
    await done();
  });

  test('scrubbing changes the frame', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    const before = await original(page);
    // gray.mp4's black box moves right at 200 px/s.
    await page.fill('#timestamp-slider', '1.5');
    await expect.poll(() => original(page), { timeout: 15_000 }).not.toBe(before);
    await expect(page.locator('#timestamp-readout')).toContainText('00:01.50');
  });

  test('the before/after split decides which side is styled', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    const stage = page.locator('#still-stage');
    const box = (await stage.boundingBox())!;
    const left = { x: box.x, y: box.y + box.height / 3, width: box.width * 0.12, height: 60 };
    const right = { ...left, x: box.x + box.width * 0.88 };
    const strips = async () => ({
      left: await page.screenshot({ clip: left }),
      right: await page.screenshot({ clip: right }),
    });
    const dragTo = async (fraction: number) => {
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.mouse.down();
      await page.mouse.move(box.x + box.width * fraction, box.y + box.height / 2, { steps: 4 });
      await page.mouse.up();
    };

    await dragTo(0.99);
    await expect(page.locator('#split-readout')).toHaveText(/^(99|100)%$/);
    const allOriginal = await strips();
    await dragTo(0.01);
    await expect(page.locator('#split-readout')).toHaveText(/^(0|1)%$/);
    const allStyled = await strips();
    expect(allOriginal.left.equals(allStyled.left)).toBe(false);

    await dragTo(0.5);
    await expect(page.locator('#split-readout')).toHaveText('50%');
    const half = await strips();
    expect(half.left.equals(allOriginal.left)).toBe(true);
    expect(half.right.equals(allStyled.right)).toBe(true);
  });

  test('the split slider and the scrubber work from the keyboard', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    await page.locator('#split-slider').focus();
    await page.keyboard.press('ArrowRight');
    await expect(page.locator('#split-readout')).toHaveText('51%');
    await page.locator('#timestamp-slider').focus();
    await page.keyboard.press('ArrowRight');
    await expect(page.locator('#timestamp-readout')).toContainText('00:00.05');
  });

  test('grain, border, aspect and resolution update the preview without exporting', async ({
    page,
  }) => {
    const done = watchForExport(page);
    await loadClip(page, 'wide.mp4');
    let hash = await styled(page);

    await page.fill('#grain-slider', '0');
    hash = await styledChangesFrom(page, hash);
    await page.locator('#border-toggle').evaluate((input: HTMLInputElement) => {
      input.checked = false;
      input.dispatchEvent(new Event('change', { bubbles: true }));
    });
    hash = await styledChangesFrom(page, hash);
    await page.selectOption('#aspect-select', 'pillarbox');
    hash = await styledChangesFrom(page, hash);
    await page.selectOption('#resolution-select', '480p');
    hash = await styledChangesFrom(page, hash);
    expect(hash.startsWith('640x480:')).toBe(true);
    await expect(page.locator('#output-dimensions')).toHaveText('Out 640×480');
    await done();
  });
});

test.describe('rendering', () => {
  test.beforeEach(async ({ page }) => {
    await removeSavePicker(page);
  });

  test('a preview clip plays from a blob URL', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    await page.click('#tab-clip');
    await page.fill('#preview-duration', '1');
    await page.click('#render-preview-btn');
    const video = page.locator('#preview-video');
    await expect(video).toBeVisible({ timeout: 90_000 });
    expect(await video.getAttribute('src')).toMatch(/^blob:/);
    const played = await video.evaluate(async (element: HTMLVideoElement) => {
      element.muted = true;
      await element.play();
      await new Promise((resolve) => setTimeout(resolve, 300));
      return { time: element.currentTime, duration: element.duration, width: element.videoWidth };
    });
    expect(played.time).toBeGreaterThan(0);
    expect(played.duration).toBeCloseTo(1, 0);
    expect(played.width).toBe(960);
  });

  test('a full export shows progress to 100% and saves a valid MP4', async ({ page }) => {
    await loadClip(page, 'av.mp4');
    await page.click('#render-full-btn');
    await expect(page.locator('#export-progress')).toBeVisible();
    await expect(page.locator('#download-mp4-btn')).toBeVisible({ timeout: 90_000 });
    await expect(page.locator('#export-progress')).toHaveJSProperty('value', 1);
    await expect(page.locator('#render-status-badge')).toHaveText('Done');
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.click('#download-mp4-btn'),
    ]);
    expect(download.suggestedFilename()).toBe('av_super8.mp4');
    const out = fixturePath('studio-export.mp4');
    await download.saveAs(out);
    const probe = probeVideo(out);
    expect([probe.codec, probe.width, probe.height]).toEqual(['h264', 960, 720]);
    expect(Math.abs(probe.duration - 2)).toBeLessThanOrEqual(0.15);
  });

  test('a source without audio explains why the export has none', async ({ page }) => {
    await loadClip(page, 'chart.mp4');
    await page.click('#render-full-btn');
    await expect(page.locator('#download-mp4-btn')).toBeVisible({ timeout: 90_000 });
    await expect(page.locator('#audio-note')).toHaveText('The source has no audio track.');
  });

  test('cancelling an export stops it and leaves the studio usable', async ({ page }) => {
    await loadClip(page, 'wide.mp4');
    // 240 frames at 1080p is long enough to cancel part way through.
    await page.selectOption('#resolution-select', '1080p');
    await page.fill('#fps-input', '120');
    await page.locator('#fps-input').blur();
    await page.click('#render-full-btn');
    await expect(page.locator('#render-status-text')).toContainText('Rendering');
    await expect(page.locator('#render-full-btn')).toBeDisabled();
    await page.click('#cancel-export-btn');
    await expect(page.locator('#render-status-badge')).toHaveText('Cancelled');
    await expect(page.locator('#render-status-text')).toContainText('cancelled');
    await expect(page.locator('#download-mp4-btn')).toBeHidden();
    await expect(page.locator('#cancel-export-btn')).toBeHidden();
    await expect(page.locator('#render-full-btn')).toBeEnabled();

    const before = await styled(page);
    await page.locator('.stock-card[data-stock="plusx"]').click();
    await styledChangesFrom(page, before);
  });

  test('where the browser has a save picker the export streams to the chosen file', async ({
    browser,
  }) => {
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.addInitScript(() => {
      const chunks: { position: number; data: Uint8Array }[] = [];
      Object.assign(window, { savedChunks: chunks });
      Object.defineProperty(window, 'showSaveFilePicker', {
        configurable: true,
        value: async () => ({
          createWritable: async () =>
            Object.assign(
              new WritableStream({
                write(chunk: { position: number; data: Uint8Array }) {
                  chunks.push({ position: chunk.position, data: chunk.data.slice() });
                },
              }),
              { abort: async () => {} },
            ),
        }),
      });
    });
    await loadClip(page, 'gray.mp4');
    await page.click('#render-full-btn');
    await expect(page.locator('#render-status-text')).toHaveText('Saved to the file you chose.', {
      timeout: 90_000,
    });
    await expect(page.locator('#download-mp4-btn')).toBeHidden();
    const base64 = await page.evaluate(() => {
      const chunks = (
        window as unknown as { savedChunks: { position: number; data: Uint8Array }[] }
      ).savedChunks;
      const size = Math.max(...chunks.map((c) => c.position + c.data.length));
      const file = new Uint8Array(size);
      for (const chunk of chunks) file.set(chunk.data, chunk.position);
      let binary = '';
      for (const byte of file) binary += String.fromCharCode(byte);
      return btoa(binary);
    });
    const out = fixturePath('studio-streamed.mp4');
    writeFileSync(out, Buffer.from(base64, 'base64'));
    const probe = probeVideo(out);
    expect([probe.codec, probe.width, probe.height]).toEqual(['h264', 960, 720]);
    expect(Math.abs(probe.duration - 2)).toBeLessThanOrEqual(0.15);
    await context.close();
  });

  test('dismissing the save dialog cancels the export without an error', async ({ browser }) => {
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.addInitScript(() => {
      Object.defineProperty(window, 'showSaveFilePicker', {
        configurable: true,
        value: async () => {
          throw new DOMException('The user aborted a request.', 'AbortError');
        },
      });
    });
    await loadClip(page, 'gray.mp4');
    await page.click('#render-full-btn');
    await expect(page.locator('#render-status-text')).toContainText('no file was chosen');
    await expect(page.locator('#error-banner')).toBeHidden();
    await expect(page.locator('#render-full-btn')).toBeEnabled();
    await context.close();
  });
});

test('without WebCodecs encoding the page names the missing API and disables export', async ({
  page,
}) => {
  await page.addInitScript(() => {
    delete (window as unknown as Record<string, unknown>).VideoEncoder;
  });
  await page.goto('/');
  await expect(page.locator('#unsupported')).toBeVisible();
  await expect(page.locator('#unsupported')).toContainText('WebCodecs VideoEncoder');
  await page.setInputFiles('#file-input', fixturePath('gray.mp4'));
  await expect(page.locator('#studio-workspace')).toBeVisible();
  await expect(page.locator('#render-full-btn')).toBeDisabled();
  await expect(page.locator('#render-preview-btn')).toBeDisabled();
});
