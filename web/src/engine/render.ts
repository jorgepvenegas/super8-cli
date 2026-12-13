import {
  ALL_FORMATS,
  BlobSource,
  BufferTarget,
  CanvasSource,
  Input,
  Mp4OutputFormat,
  Output,
  QUALITY_HIGH,
  VideoSampleSink,
} from 'mediabunny';
import { gradeUniforms } from './grade';
import { createGradeRenderer } from './gl';
import { getPreset, type FilmStock } from './presets';

export interface RenderOptions {
  stock: FilmStock;
  fps: number;
  width: number;
  height: number;
}

export async function renderVideo(
  file: File,
  options: RenderOptions,
  onProgress: (fraction: number) => void,
  signal?: AbortSignal,
): Promise<Blob> {
  const { stock, fps, width, height } = options;
  const input = new Input({ source: new BlobSource(file), formats: ALL_FORMATS });
  const target = new BufferTarget();
  const output = new Output({ format: new Mp4OutputFormat({ fastStart: 'in-memory' }), target });
  try {
    const track = await input.getPrimaryVideoTrack();
    if (!track) throw new Error('The file has no video track');

    const renderer = createGradeRenderer(width, height, gradeUniforms(getPreset(stock)));
    const source = new CanvasSource(renderer.canvas, { codec: 'avc', quality: QUALITY_HIGH });
    output.addVideoTrack(source, { frameRate: fps });
    await output.start();

    const firstTimestamp = await track.getFirstTimestamp();
    const duration = (await track.computeDuration()) - firstTimestamp;
    const frameCount = Math.max(1, Math.round(duration * fps));
    // Output grid timestamps; each takes the source frame showing at that instant.
    const gridTimes = Array.from({ length: frameCount }, (_, i) => firstTimestamp + i / fps);

    const sink = new VideoSampleSink(track);
    let index = 0;
    for await (const sample of sink.samplesAtTimestamps(gridTimes)) {
      if (signal?.aborted) throw new DOMException('Render cancelled', 'AbortError');
      if (sample) {
        try {
          renderer.draw(sample.toCanvasImageSource(), sample.displayWidth, sample.displayHeight);
        } finally {
          sample.close();
        }
        await source.add(index / fps, 1 / fps);
      }
      index += 1;
      onProgress(index / frameCount);
    }
    await output.finalize();
  } catch (error) {
    await output.cancel();
    throw error;
  } finally {
    input.dispose();
  }
  return new Blob([target.buffer!], { type: 'video/mp4' });
}
