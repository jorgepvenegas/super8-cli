import { execFileSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { fixturePath } from './probe';
import { dirname } from 'node:path';

/** Generates a synthetic 2 s, 640x480, 30 fps H.264 clip with a neutral-gray mean. */
export default function globalSetup(): void {
  const out = fixturePath('gray.mp4');
  mkdirSync(dirname(out), { recursive: true });
  const motion =
    "drawbox=x='t*200':y=100:w=80:h=80:color=black:t=fill," +
    "drawbox=x='t*200':y=180:w=80:h=80:color=white:t=fill";
  try {
    execFileSync(
      'ffmpeg',
      [
        '-y',
        '-loglevel',
        'error',
        '-f',
        'lavfi',
        '-i',
        'color=c=0x808080:s=640x480:r=30:d=2',
      ].concat(['-vf', motion, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', out]),
      { stdio: 'inherit' },
    );
  } catch (error) {
    throw new Error(`ffmpeg is required to generate e2e fixtures: ${error}`);
  }
}
