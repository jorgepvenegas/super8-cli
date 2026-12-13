import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';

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

/** Mean [r, g, b] (0-255) over the whole frame at `seconds`. */
export function frameMeanRgb(path: string, seconds: number): [number, number, number] {
  const raw = execFileSync(
    'ffmpeg',
    ['-v', 'error', '-ss', String(seconds), '-i', path, '-frames:v', '1'].concat([
      '-vf',
      'scale=1:1:flags=area',
      '-f',
      'rawvideo',
      '-pix_fmt',
      'rgb24',
      '-',
    ]),
  );
  return [raw[0], raw[1], raw[2]];
}
