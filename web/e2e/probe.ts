import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import type { Page } from '@playwright/test';

export const fixturePath = (name: string) => resolve('test-results', 'fixtures', name);

export interface VideoProbe {
  codec: string;
  width: number;
  height: number;
  frameRate: string;
  duration: number;
}

export function probeVideo(path: string): VideoProbe {
  const json = JSON.parse(
    execFileSync('ffprobe', [
      '-v',
      'error',
      '-show_streams',
      '-show_format',
      '-of',
      'json',
      path,
    ]).toString(),
  );
  const video = json.streams.find((s: { codec_type: string }) => s.codec_type === 'video');
  return {
    codec: video.codec_name,
    width: video.width,
    height: video.height,
    frameRate: video.r_frame_rate,
    duration: Number(json.format.duration),
  };
}

/** The decoded frame at `seconds` as packed 8-bit RGB, the way ffmpeg's default decode sees it. */
export function frameRgb(
  path: string,
  seconds: number,
): { data: Buffer; width: number; height: number } {
  const { width, height } = probeVideo(path);
  const data = execFileSync(
    'ffmpeg',
    ['-v', 'error', '-ss', String(seconds), '-i', path, '-frames:v', '1'].concat([
      '-f',
      'rawvideo',
      '-pix_fmt',
      'rgb24',
      '-',
    ]),
    { maxBuffer: 1 << 28 },
  );
  return { data, width, height };
}

/** Mean [r, g, b] (0-255) over the whole frame at `seconds`. */
export function frameMeanRgb(path: string, seconds: number): [number, number, number] {
  const { data } = frameRgb(path, seconds);
  const sum = [0, 0, 0];
  for (let i = 0; i < data.length; i += 3) {
    sum[0] += data[i];
    sum[1] += data[i + 1];
    sum[2] += data[i + 2];
  }
  const pixels = data.length / 3;
  return [sum[0] / pixels, sum[1] / pixels, sum[2] / pixels];
}

/** Mean [r, g, b] over the pixel rectangle [x0, x1) x [y0, y1) of the frame at `seconds`. */
export function regionMeanRgb(
  path: string,
  seconds: number,
  [x0, y0, x1, y1]: [number, number, number, number],
): [number, number, number] {
  const { data, width } = frameRgb(path, seconds);
  const sum = [0, 0, 0];
  for (let y = y0; y < y1; y++) {
    for (let x = x0; x < x1; x++) {
      for (let c = 0; c < 3; c++) sum[c] += data[(y * width + x) * 3 + c];
    }
  }
  const pixels = (x1 - x0) * (y1 - y0);
  return [sum[0] / pixels, sum[1] / pixels, sum[2] / pixels];
}

/** Mean absolute difference per channel (0-255) between two same-sized frames. */
export function meanAbsDifference(
  a: { data: Buffer },
  b: { data: Buffer },
): [number, number, number] {
  if (a.data.length !== b.data.length) throw new Error('Frames differ in size');
  const sum = [0, 0, 0];
  for (let i = 0; i < a.data.length; i += 3) {
    for (let c = 0; c < 3; c++) sum[c] += Math.abs(a.data[i + c] - b.data[i + c]);
  }
  const pixels = a.data.length / 3;
  return [sum[0] / pixels, sum[1] / pixels, sum[2] / pixels];
}

export interface UiOptions {
  stock: string;
  resolution: string;
  aspect: string;
  fps: number;
  grain: number;
  wear: number;
  spliceFlash: string;
  audio: string;
  border: boolean;
  previewStart: number;
  previewSeconds: number;
}

/** Makes the studio fall back to a download link; Chrome's save dialog cannot be driven. */
export async function removeSavePicker(page: Page): Promise<void> {
  await page.addInitScript(() => {
    Object.defineProperty(window, 'showSaveFilePicker', { value: undefined, configurable: true });
  });
}

/** Opens the studio and picks `fixture` through the file input; resolves once a frame is drawn. */
export async function loadClip(page: Page, fixture: string): Promise<void> {
  await page.goto('/');
  // The studio mounts after its chunks load; the stock cards appear once its handlers are wired.
  await page.locator('.stock-card').first().waitFor({ state: 'attached' });
  await page.setInputFiles('#file-input', fixturePath(fixture));
  await page.locator('#still-stage.is-ready').waitFor({ timeout: 60_000 });
}

/** A hash of the pixels of the canvas `#id`, to tell whether a preview frame changed. */
export function canvasHash(page: Page, id: string): Promise<string> {
  return page.evaluate((canvasId) => {
    const canvas = document.getElementById(canvasId) as HTMLCanvasElement;
    const { data } = canvas.getContext('2d')!.getImageData(0, 0, canvas.width, canvas.height);
    let hash = 2166136261;
    for (let i = 0; i < data.length; i++) hash = Math.imul(hash ^ data[i], 16777619) >>> 0;
    return `${canvas.width}x${canvas.height}:${hash}`;
  }, id);
}

/**
 * Drives the studio: loads `fixture`, sets only the given options, and saves the MP4. A preview
 * start or length renders the preview clip and saves that; otherwise the full export is saved.
 */
export async function renderInBrowser(
  page: Page,
  fixture: string,
  options: Partial<UiOptions>,
  outName: string,
): Promise<string> {
  await removeSavePicker(page);
  await loadClip(page, fixture);
  if (options.stock !== undefined) {
    await page.locator(`.stock-card[data-stock="${options.stock}"]`).click();
  }
  const fields: [keyof UiOptions, string, 'select' | 'text'][] = [
    ['resolution', '#resolution-select', 'select'],
    ['aspect', '#aspect-select', 'select'],
    ['spliceFlash', '#splice-flash-select', 'select'],
    ['audio', '#audio-select', 'select'],
    ['fps', '#fps-input', 'text'],
    ['grain', '#grain-slider', 'text'],
    ['wear', '#wear-slider', 'text'],
  ];
  for (const [key, selector, kind] of fields) {
    const value = options[key];
    if (value === undefined) continue;
    if (kind === 'select') await page.selectOption(selector, String(value));
    else {
      await page.fill(selector, String(value));
      await page.locator(selector).blur();
    }
  }
  if (options.border !== undefined) {
    await page.locator('#border-toggle').evaluate((input: HTMLInputElement, checked) => {
      input.checked = checked;
      input.dispatchEvent(new Event('change', { bubbles: true }));
    }, options.border);
  }

  let trigger: string;
  let link: string;
  if (options.previewStart !== undefined || options.previewSeconds !== undefined) {
    await page.click('#tab-clip');
    if (options.previewStart !== undefined) {
      await page.fill('#preview-start', String(options.previewStart));
    }
    if (options.previewSeconds !== undefined) {
      await page.fill('#preview-duration', String(options.previewSeconds));
    }
    [trigger, link] = ['#render-preview-btn', '#download-preview'];
  } else {
    [trigger, link] = ['#render-full-btn', '#download-mp4-btn'];
  }
  await page.click(trigger);
  await page.locator(link).waitFor({ state: 'visible', timeout: 120_000 });
  const [download] = await Promise.all([page.waitForEvent('download'), page.click(link)]);
  const outPath = fixturePath(outName);
  await download.saveAs(outPath);
  return outPath;
}

/** Per-frame mean brightness (average of r, g, b) of the pixel rectangle [x, y, w, h]. */
export function regionMeansPerFrame(
  path: string,
  [x, y, width, height]: [number, number, number, number],
): number[] {
  const raw = execFileSync(
    'ffmpeg',
    ['-v', 'error', '-i', path, '-vf', `crop=${width}:${height}:${x}:${y}`].concat([
      '-f',
      'rawvideo',
      '-pix_fmt',
      'rgb24',
      '-',
    ]),
    { maxBuffer: 1 << 28 },
  );
  const frameBytes = width * height * 3;
  const means: number[] = [];
  for (let offset = 0; offset + frameBytes <= raw.length; offset += frameBytes) {
    let sum = 0;
    for (let i = 0; i < frameBytes; i++) sum += raw[offset + i];
    means.push(sum / frameBytes);
  }
  return means;
}

export interface AudioProbe {
  codec: string;
  channels: number;
  sampleRate: number;
  duration: number;
}

/** Every audio stream of `path`; empty when the file has none. */
export function probeAudio(path: string): AudioProbe[] {
  const json = JSON.parse(
    execFileSync('ffprobe', ['-v', 'error', '-show_streams', '-of', 'json', path]).toString(),
  );
  return json.streams
    .filter((s: { codec_type: string }) => s.codec_type === 'audio')
    .map((s: { codec_name: string; channels: number; sample_rate: string; duration: string }) => ({
      codec: s.codec_name,
      channels: s.channels,
      sampleRate: Number(s.sample_rate),
      duration: Number(s.duration),
    }));
}

/** RMS level in dB (relative to full scale) of the audio of `path` after the ffmpeg filter. */
export function audioRmsDb(path: string, filter = 'anull'): number {
  const raw = execFileSync(
    'ffmpeg',
    ['-v', 'error', '-i', path, '-vn', '-af', filter, '-ac', '1', '-ar', '44100'].concat([
      '-f',
      'f32le',
      '-',
    ]),
    { maxBuffer: 1 << 28 },
  );
  const samples = new Float32Array(raw.buffer, raw.byteOffset, Math.floor(raw.length / 4));
  let sum = 0;
  for (const sample of samples) sum += sample * sample;
  return 10 * Math.log10(sum / samples.length);
}

/** Energy above 8 kHz relative to the 300-3000 Hz band, in dB. */
export function highBandRatioDb(path: string): number {
  return (
    audioRmsDb(path, 'highpass=f=8000,highpass=f=8000') -
    audioRmsDb(path, 'highpass=f=300,lowpass=f=3000')
  );
}
