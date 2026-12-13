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

/** Drives the spike page: sets only the given options, renders `fixture`, and saves the MP4. */
export async function renderInBrowser(
  page: Page,
  fixture: string,
  options: Partial<UiOptions>,
  outName: string,
): Promise<string> {
  await page.goto('/');
  await page.setInputFiles('#file', fixturePath(fixture));
  const fields: [keyof UiOptions, string][] = [
    ['stock', '#stock'],
    ['resolution', '#resolution'],
    ['aspect', '#aspect'],
    ['fps', '#fps'],
    ['grain', '#grain'],
    ['wear', '#wear'],
    ['spliceFlash', '#splice-flash'],
    ['audio', '#audio'],
    ['previewStart', '#preview-start'],
    ['previewSeconds', '#preview-seconds'],
  ];
  for (const [key, selector] of fields) {
    const value = options[key];
    if (value === undefined) continue;
    if (
      selector === '#stock' ||
      selector === '#resolution' ||
      selector === '#aspect' ||
      selector === '#splice-flash' ||
      selector === '#audio'
    ) {
      await page.selectOption(selector, String(value));
    } else {
      await page.fill(selector, String(value));
    }
  }
  if (options.border !== undefined) await page.setChecked('#border', options.border);

  await page.click('#render');
  await page.locator('#download').waitFor({ state: 'visible', timeout: 120_000 });
  const [download] = await Promise.all([page.waitForEvent('download'), page.click('#download')]);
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
