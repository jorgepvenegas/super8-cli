import { ALL_FORMATS, BlobSource, Input, VideoSampleSink } from 'mediabunny';
import { framingFor, outputSize, type SourceGeometry } from './framing';
import { createLookRenderer, type LookRenderer } from './gl';
import { frameLook, staticLook, type StaticLook } from './look';
import { getPreset } from './presets';
import { validateRenderOptions, type RenderOptions } from './render';

export interface PreviewFrames {
  styled: ImageBitmap;
  original: ImageBitmap;
}

export interface Preview {
  /**
   * Styled and unstyled frames of the clip at `t` seconds. Requests that arrive while one is
   * being drawn collapse to the newest, and the superseded ones resolve with null.
   */
  frameAt(t: number, options: RenderOptions): Promise<PreviewFrames | null>;
  dispose(): void;
}

interface Request {
  t: number;
  options: RenderOptions;
  resolve(frames: PreviewFrames | null): void;
  reject(error: unknown): void;
}

/** The options that fix the renderer's size and static look (L9); the rest vary per frame. */
const rendererKey = (o: RenderOptions) =>
  [o.stock, o.resolution, o.aspect, o.grain, o.border].join('|');

export async function createPreview(file: File): Promise<Preview> {
  const input = new Input({ source: new BlobSource(file), formats: ALL_FORMATS });
  const track = await input.getPrimaryVideoTrack();
  if (!track) throw new Error('The file has no video track.');
  const geometry: SourceGeometry = {
    width: await track.getDisplayWidth(),
    height: await track.getDisplayHeight(),
    rotation: await track.getRotation(),
    flip: await track.getFlip(),
  };
  const firstTimestamp = await track.getFirstTimestamp();
  const clipDuration = (await track.computeDuration()) - firstTimestamp;
  const sink = new VideoSampleSink(track);

  let built: { key: string; look: StaticLook; renderer: LookRenderer } | null = null;

  function rendererFor(options: RenderOptions) {
    const key = rendererKey(options);
    if (built?.key === key) return built;
    built?.renderer.dispose();
    const [width, height] = outputSize(options.resolution, options.aspect, geometry);
    const look = staticLook(getPreset(options.stock), options, width, height);
    const framing = framingFor(options.aspect, width, height, look.weave.margin, geometry);
    built = { key, look, renderer: createLookRenderer(look, framing, geometry) };
    return built;
  }

  async function draw(t: number, options: RenderOptions): Promise<PreviewFrames> {
    validateRenderOptions(options);
    const time = Math.min(Math.max(0, t), clipDuration);
    const sample =
      (await sink.getSample(firstTimestamp + time)) ?? (await sink.getSample(firstTimestamp));
    if (!sample) throw new Error('The clip has no frame to preview.');
    try {
      const { look, renderer } = rendererFor(options);
      const image = sample.toCanvasImageSource();
      const perFrame = frameLook(look, getPreset(options.stock), options, clipDuration, time);
      renderer.draw(image, perFrame, Math.round(time * options.fps));
      const styled = await createImageBitmap(renderer.canvas);
      renderer.drawOriginal(image);
      return { styled, original: await createImageBitmap(renderer.canvas) };
    } finally {
      sample.close();
    }
  }

  let latest: Request | null = null;
  let drawing = false;

  async function drain() {
    drawing = true;
    while (latest) {
      const request: Request = latest;
      latest = null;
      try {
        request.resolve(await draw(request.t, request.options));
      } catch (error) {
        request.reject(error);
      }
    }
    drawing = false;
  }

  return {
    frameAt: (t, options) =>
      new Promise((resolve, reject) => {
        latest?.resolve(null);
        latest = { t, options, resolve, reject };
        if (!drawing) void drain();
      }),
    dispose() {
      latest?.resolve(null);
      latest = null;
      built?.renderer.dispose();
      input.dispose();
    },
  };
}
