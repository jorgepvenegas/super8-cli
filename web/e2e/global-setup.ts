import { execFileSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { dirname } from 'node:path';
import { resolve } from 'node:path';
import { fixturePath } from './probe';

function ffmpeg(args: string[]): void {
  try {
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...args], { stdio: 'inherit' });
  } catch (error) {
    throw new Error(`ffmpeg is required to generate e2e fixtures: ${error}`);
  }
}

// The colours of the chart's solid patches: primaries, secondaries, white, gray, skin tones, sky,
// foliage and near-black. Two rows of eight 80x120 patches.
const PATCHES = [
  ['FF0000', '00FF00', '0000FF', 'FFFF00', '00FFFF', 'FF00FF', 'FFFFFF', '777777'],
  ['FFDBAC', 'F1C27D', 'E0AC69', 'C68642', '8D5524', '87CEEB', '4B7B3A', '202020'],
];

const BT709_TAGS = [
  '-colorspace',
  'bt709',
  '-color_primaries',
  'bt709',
  '-color_trc',
  'bt709',
  '-color_range',
  'tv',
];

/** A 640x480 colour chart: patches, a gray ramp and a hue sweep, so every stage has content. */
function chartClip(out: string, fps: number): void {
  const boxes = PATCHES.flatMap((row, r) =>
    row.map((color, c) => `drawbox=x=${c * 80}:y=${r * 120}:w=80:h=120:color=0x${color}:t=fill`),
  );
  ffmpeg([
    '-f',
    'lavfi',
    '-i',
    `color=c=black:s=640x240:r=${fps}:d=2,${boxes.join(',')},format=yuv420p`,
    '-f',
    'lavfi',
    '-i',
    `nullsrc=s=640x120:r=${fps}:d=2,format=yuv420p,geq=lum='16+219*X/W':cb=128:cr=128`,
    '-f',
    'lavfi',
    '-i',
    `nullsrc=s=640x120:r=${fps}:d=2,format=yuv420p,geq=lum='128+60*(Y/H-0.5)':cb='128+100*sin(2*PI*X/W)':cr='128+100*cos(2*PI*X/W)'`,
    '-filter_complex',
    '[0][1][2]vstack=inputs=3',
    ...BT709_TAGS,
    '-c:v',
    'libx264',
    '-pix_fmt',
    'yuv420p',
    out,
  ]);
}

/** A 2 s test-pattern clip of the given size, for the aspect cases. */
function patternClip(out: string, size: string): void {
  ffmpeg([
    '-f',
    'lavfi',
    '-i',
    `testsrc2=s=${size}:r=30:d=2`,
    ...BT709_TAGS,
    '-c:v',
    'libx264',
    '-pix_fmt',
    'yuv420p',
    out,
  ]);
}

/**
 * A 2 s 640x480 clip with stereo audio: 440 Hz on the left, 2.5 kHz on the right, and white noise
 * at -30 dB on both, so there is energy above 8 kHz for the band-limit to remove. `rate` is the
 * audio sample rate.
 */
function audioClip(out: string, rate: number): void {
  ffmpeg([
    '-f',
    'lavfi',
    '-i',
    'testsrc2=s=640x480:r=30:d=2',
    '-f',
    'lavfi',
    '-i',
    `sine=f=440:r=${rate}:d=2`,
    '-f',
    'lavfi',
    '-i',
    `sine=f=2500:r=${rate}:d=2`,
    '-f',
    'lavfi',
    '-i',
    `anoisesrc=color=white:amplitude=0.0316:r=${rate}:d=2:seed=1`,
    '-filter_complex',
    '[3]asplit=2[n1][n2];[1][n1]amix=inputs=2:normalize=0[l];[2][n2]amix=inputs=2:normalize=0[r];[l][r]amerge=inputs=2[a]',
    '-map',
    '0:v',
    '-map',
    '[a]',
    ...BT709_TAGS,
    '-c:v',
    'libx264',
    '-pix_fmt',
    'yuv420p',
    '-c:a',
    'aac',
    out,
  ]);
}

/** Generates every synthetic e2e clip; nothing third-party is committed. */
export default function globalSetup(): void {
  mkdirSync(dirname(fixturePath('gray.mp4')), { recursive: true });

  // A 2 s, 640x480, 30 fps neutral-gray clip with a black box moving right at 200 px/s.
  ffmpeg([
    '-f',
    'lavfi',
    '-i',
    'color=c=0x808080:s=640x480:r=30:d=2',
    '-f',
    'lavfi',
    '-i',
    'color=c=black:s=80x80:r=30:d=2',
    '-filter_complex',
    "[0][1]overlay=x='t*200':y=100",
    '-c:v',
    'libx264',
    '-pix_fmt',
    'yuv420p',
    fixturePath('gray.mp4'),
  ]);

  chartClip(fixturePath('chart.mp4'), 30);
  chartClip(fixturePath('chart24.mp4'), 24);
  // The chart again, stored upright but flagged with a display rotation (a phone-style clip).
  ffmpeg([
    '-display_rotation',
    '90',
    '-i',
    fixturePath('chart.mp4'),
    '-c',
    'copy',
    fixturePath('chart-rot90.mp4'),
  ]);
  patternClip(fixturePath('wide.mp4'), '1280x720');
  patternClip(fixturePath('tall.mp4'), '720x1280');
  audioClip(fixturePath('av.mp4'), 44100);
  audioClip(fixturePath('av48.mp4'), 48000);
  // The CLI's vintage audio on the same clip, for the audio parity check.
  execFileSync(
    'uv',
    [
      'run',
      '--no-sync',
      'super8',
      fixturePath('av.mp4'),
      '--audio',
      'vintage',
      '--resolution',
      '480p',
      '-o',
      fixturePath('av-cli-vintage.mp4'),
      '-y',
    ],
    { cwd: resolve('..'), stdio: 'inherit' },
  );
}
