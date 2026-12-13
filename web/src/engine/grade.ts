import type { Rgb, StockPreset } from './presets';

/** Luma weights of the CLI's monochrome `colorchannelmixer` rows. */
const MONO_LUMA: Rgb = [0.32, 0.56, 0.12];
const IDENTITY_MIXER = [1, 0, 0, 0, 1, 0, 0, 0, 1];

export interface GradeUniforms {
  /** Row-major 3x3 channel mixer applied first; identity for colour stocks. */
  mixer: number[];
  /** colorbalance offsets; all zero for monochrome stocks. */
  shadows: Rgb;
  midtones: Rgb;
  highlights: Rgb;
  contrast: number;
  brightness: number;
  saturation: number;
  gamma: number;
}

const ZERO: Rgb = [0, 0, 0];

export function gradeUniforms(preset: StockPreset): GradeUniforms {
  const tint = preset.monochrome_tint ?? [1, 1, 1];
  return {
    mixer: preset.monochrome ? tint.flatMap((t) => MONO_LUMA.map((w) => w * t)) : IDENTITY_MIXER,
    shadows: preset.monochrome ? ZERO : preset.shadows_rgb,
    midtones: preset.monochrome ? ZERO : preset.midtones_rgb,
    highlights: preset.monochrome ? ZERO : preset.highlights_rgb,
    contrast: preset.contrast,
    brightness: preset.brightness,
    saturation: preset.saturation,
    gamma: preset.gamma,
  };
}

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

/**
 * TypeScript mirror of the fragment shader's grade math, used by unit tests.
 * colorbalance follows FFmpeg's vf_colorbalance.c (non-preserve-lightness); eq follows
 * the contrast/brightness/gamma luma curve with saturation scaling chroma.
 */
export function applyGrade(rgb: Rgb, u: GradeUniforms): Rgb {
  const [r, g, b] = rgb;
  const mixed = [0, 1, 2].map((row) =>
    clamp01(u.mixer[row * 3] * r + u.mixer[row * 3 + 1] * g + u.mixer[row * 3 + 2] * b),
  );
  const lightness = (Math.max(...mixed) + Math.min(...mixed)) / 2;
  const a = 4;
  const bias = 0.333;
  const scale = 0.7;
  const shadowW = clamp01((bias - lightness) * a + 0.5) * scale;
  const midW =
    clamp01((lightness - bias) * a + 0.5) * clamp01((1 - lightness - bias) * a + 0.5) * scale;
  const highW = clamp01((lightness + bias - 1) * a + 0.5) * scale;
  const balanced = mixed.map((v, i) =>
    clamp01(v + u.shadows[i] * shadowW + u.midtones[i] * midW + u.highlights[i] * highW),
  );

  const luma = 0.2126 * balanced[0] + 0.7152 * balanced[1] + 0.0722 * balanced[2];
  const curved = clamp01((luma - 0.5) * u.contrast + 0.5 + u.brightness) ** (1 / u.gamma);
  return balanced.map((v) => clamp01(curved + (v - luma) * u.saturation)) as Rgb;
}
