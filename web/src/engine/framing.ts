import { engine, type AspectMode, type WeaveAxis } from './presets';

export type Rotation = 0 | 90 | 180 | 270;

export interface SourceGeometry {
  /** Display size in square pixels, after pixel aspect ratio and rotation. */
  width: number;
  height: number;
  rotation: Rotation;
  /** Horizontal flip, applied after rotation. */
  flip: boolean;
}

/** Python's round(): halves go to the even neighbour, which the CLI's sizing relies on. */
export function roundHalfEven(value: number): number {
  const floor = Math.floor(value);
  const diff = value - floor;
  if (diff < 0.5) return floor;
  if (diff > 0.5) return floor + 1;
  return floor % 2 === 0 ? floor : floor + 1;
}

const roundEven = (value: number) => Math.max(2, roundHalfEven(value / 2) * 2);

/** Mirrors `resolve_output_dimensions`. */
export function outputSize(
  resolution: string,
  aspect: AspectMode,
  source: { width: number; height: number },
): [number, number] {
  const preset = engine.resolutions[resolution];
  if (!preset) throw new Error(`Unknown resolution '${resolution}'`);
  const [width, height] = preset;
  if (aspect !== 'original') return [width, height];
  const shortEdge = Math.min(source.width, source.height);
  if (shortEdge > height) {
    const scale = height / shortEdge;
    return [roundEven(source.width * scale), roundEven(source.height * scale)];
  }
  return [roundEven(source.width), roundEven(source.height)];
}

/** Spatial filter scale relative to the 720p short-edge baseline (`_spatial_scale`). */
export const spatialScale = (width: number, height: number) =>
  Math.min(width, height) / engine.reference_short_edge;

export interface Weave {
  /** Amplitude in pixels as printed into the CLI's crop expression (two decimals). */
  amplitude: number;
  /** Extra pixels on every side that the weave crop can move within. */
  margin: number;
}

/** Mirrors the amplitude and margin of `_build_framing_filters`. */
export function weaveFor(weaveAmplitude: number, scale: number): Weave {
  const raw = Math.max(0, weaveAmplitude * scale);
  return { amplitude: Number(raw.toFixed(2)), margin: raw > 0 ? Math.ceil(raw) : 0 };
}

const evenFloor = (value: number) => value & ~1;

/** Crop window origin inside the overscaled frame at time `t` (even pixels, like yuv420p crop). */
export function weaveOffset(weave: Weave, t: number): [number, number] {
  const { amplitude, margin } = weave;
  if (margin === 0) return [0, 0];
  const axis = ({ frequency, depth, modulation_frequency }: WeaveAxis) =>
    2 * Math.PI * t * frequency + depth * Math.sin(2 * Math.PI * t * modulation_frequency);
  const x = margin + amplitude * Math.sin(axis(engine.weave.x));
  const y = margin + amplitude * Math.cos(axis(engine.weave.y));
  const clip = (v: number) => evenFloor(Math.min(2 * margin, Math.max(0, roundHalfEven(v))));
  return [clip(x), clip(y)];
}

export interface Framing {
  /** Overscaled frame (output plus weave margin on every side). */
  overscaledWidth: number;
  overscaledHeight: number;
  /** Source image scaled into the overscaled frame, and where its top-left sits there. */
  imageWidth: number;
  imageHeight: number;
  originX: number;
  originY: number;
}

/** Mirrors `_build_aspect_filters`: scale, then crop or pad, onto the overscaled frame. */
export function framingFor(
  aspect: AspectMode,
  width: number,
  height: number,
  margin: number,
  source: { width: number; height: number },
): Framing {
  const overscaledWidth = width + 2 * margin;
  const overscaledHeight = height + 2 * margin;
  if (aspect === 'original') {
    return {
      overscaledWidth,
      overscaledHeight,
      imageWidth: overscaledWidth,
      imageHeight: overscaledHeight,
      originX: 0,
      originY: 0,
    };
  }
  // scale's force_original_aspect_ratio: the other edge follows the source aspect, rounded.
  const widthForHeight = Math.round((overscaledHeight * source.width) / source.height);
  const heightForWidth = Math.round((overscaledWidth * source.height) / source.width);
  const fit = aspect === 'crop' ? Math.max : Math.min;
  const imageWidth = fit(overscaledWidth, widthForHeight);
  const imageHeight = fit(overscaledHeight, heightForWidth);
  // crop's default x is (in_w - out_w) / 2 and pad's is (ow - iw) / 2, both even-aligned on yuv420p.
  const centre = (frame: number, image: number) =>
    aspect === 'crop'
      ? 0 - evenFloor(Math.trunc((image - frame) / 2))
      : evenFloor(Math.trunc((frame - image) / 2));
  return {
    overscaledWidth,
    overscaledHeight,
    imageWidth,
    imageHeight,
    originX: centre(overscaledWidth, imageWidth),
    originY: centre(overscaledHeight, imageHeight),
  };
}

/**
 * Affine map from display-space coordinates (0..1, origin top-left) to texture coordinates of the
 * undisplayed source frame, as [a, b, c, d, e, f]: tc = (a*u + b*v + c, d*u + e*v + f).
 */
export function displayToTexture(
  rotation: Rotation,
  flip: boolean,
): [number, number, number, number, number, number] {
  const flipU = flip ? -1 : 1;
  const flipC = flip ? 1 : 0;
  switch (rotation) {
    case 0:
      return [flipU, 0, flipC, 0, 1, 0];
    case 90:
      return [0, 1, 0, -flipU, 0, 1 - flipC];
    case 180:
      return [-flipU, 0, 1 - flipC, 0, -1, 1];
    case 270:
      return [0, -1, 1, flipU, 0, flipC];
  }
}

export interface PreviewWindow {
  /** Start offset from the first frame, in seconds. */
  start: number;
  duration: number;
}

/** Mirrors `_effective_clip_duration` for the `-ss`/`-t` window. */
export function previewWindow(
  clipDuration: number,
  previewStart: number,
  previewSeconds: number | null,
): PreviewWindow {
  const remaining = Math.max(0, clipDuration - previewStart);
  const duration = previewSeconds === null ? remaining : Math.min(remaining, previewSeconds);
  if (duration <= 0) throw new Error('Preview start is at or past the end of the clip');
  return { start: previewStart, duration };
}

/** Output frames the `fps` filter emits for a clip of `duration` seconds. */
export const outputFrameCount = (duration: number, fps: number) =>
  Math.max(1, Math.round(duration * fps));

/**
 * Time at which to pick the source frame for output slot `slot`. The `fps` filter rounds source
 * timestamps to the nearest slot, so slot n shows the last frame earlier than (n + 0.5) / fps;
 * the epsilon keeps exact halves (24 fps to 18 fps) on the earlier frame, as FFmpeg does.
 */
export const sourceTimeForSlot = (slot: number, fps: number) => (slot + 0.5) / fps - 1e-4;
