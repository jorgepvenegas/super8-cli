import { roundHalfEven, spatialScale, weaveFor, weaveOffset, type Weave } from './framing';
import {
  engine,
  type FlashBand,
  type Rgb,
  type SpliceFlashMode,
  type StockPreset,
} from './presets';

/** `format(value, '.<digits>f')` as the CLI prints into the filtergraph, read back as a number. */
const printed = (value: number, digits: number) => Number(value.toFixed(digits));
const clip = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value));
const clip01 = (value: number) => clip(value, 0, 1);

export interface UnsharpSettings {
  /** Odd binomial kernel size, in luma pixels (chroma uses the same size on its half-size planes). */
  size: number;
  lumaAmount: number;
  chromaAmount: number;
}

/** Mirrors `_build_unsharp_filter`: negative amounts blur. */
export function unsharpFor(scale: number, softness: number): UnsharpSettings {
  const size = Math.max(3, Math.min(13, 2 * roundHalfEven(2 * scale) + 1));
  const clamped = Math.max(0, softness);
  return {
    size,
    lumaAmount: printed(Math.max(-1.5, -0.35 * clamped), 2) + 0,
    chromaAmount: printed(Math.max(-1.5, -0.2 * clamped), 2) + 0,
  };
}

export interface GradeSettings {
  /** Row-major 3x3 channel mixer applied first; identity for colour stocks. */
  mixer: number[];
  /** colorbalance offsets; all zero for monochrome stocks. */
  shadows: Rgb;
  midtones: Rgb;
  highlights: Rgb;
}

const IDENTITY_MIXER = [1, 0, 0, 0, 1, 0, 0, 0, 1];
const ZERO: Rgb = [0, 0, 0];

export function gradeFor(preset: StockPreset): GradeSettings {
  if (preset.monochrome) {
    return {
      mixer: engine.mono_mixers[preset.stock],
      shadows: ZERO,
      midtones: ZERO,
      highlights: ZERO,
    };
  }
  return {
    mixer: IDENTITY_MIXER,
    shadows: preset.shadows_rgb,
    midtones: preset.midtones_rgb,
    highlights: preset.highlights_rgb,
  };
}

export interface HalationSettings {
  strength: number;
  sigma: number;
  /** Per RGB channel, on the 0-255 scale: the lutrgb `clip((val - threshold) * gain)`. */
  thresholds: Rgb;
  gains: Rgb;
}

/** Mirrors the halation branch of `build_filter_complex`; null when the stock has none. */
export function halationFor(preset: StockPreset, scale: number): HalationSettings | null {
  if (preset.halation_strength <= 0 || preset.halation_radius <= 0) return null;
  const lut = engine.halation_luts[preset.stock];
  return {
    strength: printed(preset.halation_strength, 3),
    sigma: printed(Math.max(0.5, preset.halation_radius * scale), 2),
    thresholds: lut.map(([threshold]) => threshold),
    gains: lut.map(([, gain]) => gain),
  };
}

export interface EqSettings {
  contrast: number;
  brightness: number;
  saturation: number;
  gamma: number;
}

export const eqFor = (preset: StockPreset): EqSettings => ({
  contrast: printed(preset.contrast, 3),
  brightness: printed(preset.brightness, 3),
  saturation: printed(preset.saturation, 3),
  gamma: printed(preset.gamma, 3),
});

export interface GrainSettings {
  /** Uniform noise width in 8-bit code values on luma and on each chroma plane; 0 disables. */
  luma: number;
  chroma: number;
}

/** Mirrors `_build_grain_filter`. */
export function grainFor(preset: StockPreset, grain: number): GrainSettings {
  if (grain === 0) return { luma: 0, chroma: 0 };
  const luma = Math.min(100, roundHalfEven(preset.grain_strength * grain));
  if (luma <= 0) return { luma: 0, chroma: 0 };
  return { luma, chroma: preset.monochrome ? 0 : Math.max(1, Math.floor(luma / 3)) };
}

/** Mirrors `_build_flicker_filter`: eq brightness (0-1 scale) at time `t`. */
export function flickerBrightness(flickerStrength: number, t: number): number {
  if (flickerStrength <= 0) return 0;
  const { amplitude1, frequency1, amplitude2, frequency2 } = engine.flicker;
  const amp1 = printed(amplitude1 * flickerStrength, 3);
  const amp2 = printed(amplitude2 * flickerStrength, 3);
  return (
    amp1 * Math.sin(2 * Math.PI * t * frequency1) + amp2 * Math.sin(2 * Math.PI * t * frequency2)
  );
}

/** The vignette angle as the CLI prints it (radians). */
export const vignetteAngle = (preset: StockPreset) => printed(preset.vignette_angle, 3);

export interface Box {
  /** Pixel rectangle, x1 and y1 exclusive. */
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  /** 0-255 RGB; the shader blends it in the video's YUV domain like drawbox. */
  rgb: Rgb;
  alpha: number;
}

const TONES: Record<string, Rgb> = { white: [255, 255, 255], black: [0, 0, 0] };

/** FFmpeg's `mod(x, y)`. */
const mod = (x: number, y: number) => x - y * Math.floor(x / y);
/** FFmpeg's `between(x, min, max)` is inclusive on both ends. */
const between = (x: number, min: number, max: number) => x >= min && x <= max;

/**
 * Mirrors `_build_wear_filters`: the scratch and dust boxes enabled at time `t`.
 * `timestampOffset` shifts the clock the way the CLI does for single-frame previews.
 */
export function wearBoxes(
  wear: number,
  fps: number,
  width: number,
  height: number,
  scale: number,
  t: number,
  timestampOffset = 0,
): Box[] {
  if (wear === 0) return [];
  const clock = t + timestampOffset;
  const boxes: Box[] = [];

  const scratchWidth = Math.max(1, roundHalfEven(1.4 * scale));
  const burst = 0.14 + 0.16 * wear;
  for (const [xFrac, drift, period, phase, tone, baseAlpha, minWear] of engine.scratch_tracks) {
    if (wear < minWear) continue;
    const stepDuration = burst / drift.length;
    const alpha = printed(Math.min(0.55, baseAlpha * (0.35 + 0.65 * wear)), 2);
    drift.forEach((driftPx, index) => {
      const x = clip(roundHalfEven(width * xFrac + driftPx * scale), 0, width - scratchWidth);
      const start = printed(phase + index * stepDuration, 3);
      const end = printed(phase + index * stepDuration + stepDuration, 3);
      if (between(mod(clock, printed(period, 2)), start, end)) {
        boxes.push({ x0: x, y0: 0, x1: x + scratchWidth, y1: height, rgb: TONES[tone], alpha });
      }
    });
  }

  const speckCount = Math.max(3, Math.min(engine.dust_specs.length, roundHalfEven(2 + 10 * wear)));
  const speckDuration = Math.max(0.055, Math.min(0.11, 1.5 / fps));
  for (const [xFrac, yFrac, wPx, hPx, period, phase, tone, baseAlpha] of engine.dust_specs.slice(
    0,
    speckCount,
  )) {
    const boxWidth = Math.max(1, roundHalfEven(wPx * scale));
    const boxHeight = Math.max(1, roundHalfEven(hPx * scale));
    const x = clip(roundHalfEven(width * xFrac), 0, width - boxWidth);
    const y = clip(roundHalfEven(height * yFrac), 0, height - boxHeight);
    const alpha = printed(Math.min(0.8, baseAlpha * (0.45 + 0.55 * wear)), 2);
    const start = printed(phase, 3);
    const end = printed(phase + speckDuration, 3);
    if (between(mod(clock, printed(period, 2)), start, end)) {
      boxes.push({ x0: x, y0: y, x1: x + boxWidth, y1: y + boxHeight, rgb: TONES[tone], alpha });
    }
  }
  return boxes;
}

export interface SpliceFlash {
  /** Extra eq brightness (0-1 scale) applied before the colour bands. */
  brightness: number;
  /** Full-frame tinted bands active at this time. */
  bands: Box[];
}

const NO_FLASH: SpliceFlash = { brightness: 0, bands: [] };

const hexToRgb = (hex: string): Rgb => {
  const value = Number.parseInt(hex, 16);
  return [(value >> 16) & 255, (value >> 8) & 255, value & 255];
};

/**
 * Mirrors `_build_splice_flash_filters` at time `t`. `clipDuration` is the rendered clip length
 * (null when unknown, which disables the end flash like the CLI does).
 */
export function spliceFlashAt(
  mode: SpliceFlashMode,
  neutralMonochrome: boolean,
  clipDuration: number | null,
  width: number,
  height: number,
  t: number,
  timestampOffset = 0,
): SpliceFlash {
  if (mode === 'none') return NO_FLASH;
  const hasDuration = clipDuration !== null && clipDuration > 0;
  const includeStart = mode === 'start' || mode === 'both';
  const includeEnd = (mode === 'end' || mode === 'both') && hasDuration;
  if (!includeStart && !includeEnd) return NO_FLASH;

  const baseDuration = engine.splice_flash.duration;
  const flashDuration = hasDuration ? Math.min(baseDuration, clipDuration * 0.5) : baseDuration;
  if (flashDuration <= 0) return NO_FLASH;

  const fd = printed(flashDuration, 3);
  const clock = t + timestampOffset;
  const tailStart = includeEnd ? printed(Math.max(0, clipDuration! - flashDuration), 3) : 0;
  let level = 0;
  if (includeStart) level += clip01(1 - clock / fd);
  if (includeEnd) level += clip01((clock - tailStart) / fd);

  const b1 = printed(flashDuration * 0.35, 3);
  const b2 = printed(flashDuration * 0.7, 3);
  const headActive = [
    clock >= 0 && clock < b1,
    clock >= b1 && clock < b2,
    clock >= b2 && clock < fd,
  ];
  const tail1 = printed(tailStart + flashDuration * 0.3, 3);
  const tail2 = printed(tailStart + flashDuration * 0.65, 3);
  const tailActive = [
    clock >= tail2,
    clock >= tail1 && clock < tail2,
    clock >= tailStart && clock < tail1,
  ];

  const palette: FlashBand[] = neutralMonochrome
    ? engine.splice_flash.mono_bands
    : engine.splice_flash.color_bands;
  const bands: Box[] = [];
  palette.forEach(([color, alpha], index) => {
    if ((includeStart && headActive[index]) || (includeEnd && tailActive[index])) {
      bands.push({
        x0: 0,
        y0: 0,
        x1: width,
        y1: height,
        rgb: hexToRgb(color),
        alpha: printed(alpha, 2),
      });
    }
  });
  return { brightness: 0.48 * level, bands };
}

export interface BorderGeometry {
  /** Rounded film-gate aperture; everything outside it is matte. */
  gate: { x0: number; x1: number; y0: number; y1: number; radius: number; feather: number };
  /** Left perforation. */
  sprocket: { x0: number; x1: number; y0: number; y1: number; radius: number; feather: number };
  matte: Rgb;
  sprocketColor: Rgb;
}

/** Mirrors the geometry of `_build_border_mask_chain`. */
export function borderGeometry(width: number, height: number, monochrome: boolean): BorderGeometry {
  const shortEdge = Math.min(width, height);
  const scale = spatialScale(width, height);

  const leftMargin = Math.max(8, Math.min(Math.floor(width / 4), roundHalfEven(shortEdge * 0.112)));
  const rightMargin = Math.max(
    4,
    Math.min(Math.floor(width / 8), roundHalfEven(shortEdge * 0.028)),
  );
  const topBottomMargin = Math.max(
    4,
    Math.min(Math.floor(height / 8), roundHalfEven(shortEdge * 0.038)),
  );
  const x0 = leftMargin;
  const x1 = width - rightMargin;
  const y0 = topBottomMargin;
  const y1 = height - topBottomMargin;
  const apertureRadius = Math.max(
    2,
    Math.min(
      roundHalfEven(shortEdge * 0.035),
      Math.floor((x1 - x0) / 4),
      Math.floor((y1 - y0) / 4),
    ),
  );

  const sprocketGap = Math.max(2, roundHalfEven(leftMargin * 0.16));
  const sprocketWidth = Math.max(4, roundHalfEven(leftMargin * 0.62));
  let sx1 = Math.max(5, leftMargin - sprocketGap);
  const sx0 = Math.max(1, sx1 - sprocketWidth);
  if (sx1 < sx0 + 4) sx1 = sx0 + 4;
  let sprocketHeight = Math.max(4, roundHalfEven((sx1 - sx0) * engine.sprocket_aspect_ratio));
  sprocketHeight = Math.min(sprocketHeight, Math.max(4, Math.floor((y1 - y0) / 2)));
  const sy0 = Math.floor((height - sprocketHeight) / 2);
  const sy1 = sy0 + sprocketHeight;
  const sprocketRadius = Math.max(
    1,
    Math.min(
      roundHalfEven(Math.min(sx1 - sx0, sy1 - sy0) * 0.18),
      Math.max(1, Math.floor((sx1 - sx0) / 2) - 1),
      Math.max(1, Math.floor((sy1 - sy0) / 2) - 1),
    ),
  );

  return {
    gate: { x0, x1, y0, y1, radius: apertureRadius, feather: Math.max(1.5, 2.5 * scale) },
    sprocket: {
      x0: sx0,
      x1: sx1,
      y0: sy0,
      y1: sy1,
      radius: sprocketRadius,
      feather: Math.max(1, 1.5 * scale),
    },
    matte: [8, 8, 8],
    sprocketColor: monochrome ? [225, 225, 225] : [235, 224, 205],
  };
}

export interface LookOptions {
  fps: number;
  grain: number;
  border: boolean;
  wear: number;
  spliceFlash: SpliceFlashMode;
}

/** Everything about a render that does not change from frame to frame. */
export interface StaticLook {
  width: number;
  height: number;
  scale: number;
  weave: Weave;
  unsharp: UnsharpSettings;
  grade: GradeSettings;
  halation: HalationSettings | null;
  eq: EqSettings;
  grain: GrainSettings;
  flickerStrength: number;
  vignetteAngle: number;
  border: BorderGeometry | null;
}

export function staticLook(
  preset: StockPreset,
  options: LookOptions,
  width: number,
  height: number,
): StaticLook {
  const scale = spatialScale(width, height);
  return {
    width,
    height,
    scale,
    weave: weaveFor(preset.weave_amplitude, scale),
    unsharp: unsharpFor(scale, preset.softness),
    grade: gradeFor(preset),
    halation: halationFor(preset, scale),
    eq: eqFor(preset),
    grain: grainFor(preset, options.grain),
    flickerStrength: preset.flicker_strength,
    vignetteAngle: vignetteAngle(preset),
    border: options.border ? borderGeometry(width, height, isNeutralMonochrome(preset)) : null,
  };
}

export const isNeutralMonochrome = (preset: StockPreset) =>
  preset.monochrome && preset.monochrome_tint === null;

/** The time-dependent part of the look for one output frame. */
export interface FrameLook {
  cropX: number;
  cropY: number;
  /** eq brightness from flicker, on the 0-1 scale. */
  flicker: number;
  wear: Box[];
  splice: SpliceFlash;
}

export function frameLook(
  look: StaticLook,
  preset: StockPreset,
  options: LookOptions,
  clipDuration: number | null,
  t: number,
): FrameLook {
  const [cropX, cropY] = weaveOffset(look.weave, t);
  return {
    cropX,
    cropY,
    flicker: flickerBrightness(look.flickerStrength, t),
    wear: wearBoxes(options.wear, options.fps, look.width, look.height, look.scale, t),
    splice: spliceFlashAt(
      options.spliceFlash,
      isNeutralMonochrome(preset),
      clipDuration,
      look.width,
      look.height,
      t,
    ),
  };
}
