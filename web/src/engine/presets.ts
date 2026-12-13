import presetData from '../presets.json';

export type FilmStock = string;
export type Rgb = number[];

export interface StockPreset {
  stock: FilmStock;
  name: string;
  description: string;
  monochrome: boolean;
  contrast: number;
  brightness: number;
  saturation: number;
  gamma: number;
  shadows_rgb: Rgb;
  midtones_rgb: Rgb;
  highlights_rgb: Rgb;
  grain_strength: number;
  halation_strength: number;
  halation_radius: number;
  vignette_angle: number;
  weave_amplitude: number;
  decade: string;
  swatch_colors: string[];
  monochrome_tint: Rgb | null;
  halation_lut: number[][] | null;
  flicker_strength: number;
  softness: number;
}

export type AspectMode = 'crop' | 'pillarbox' | 'original';
export type SpliceFlashMode = 'none' | 'start' | 'end' | 'both';
export type AudioMode = 'vintage' | 'keep' | 'silent';

/** The vintage chain and AAC bitrates parsed from super8.filtergraph. */
export interface AudioConstants {
  sample_rate: number;
  highpass_hz: number;
  lowpass_hz: number;
  /** Times in seconds; `points` are [input dB, output dB] pairs. */
  compand: { attack: number; decay: number; points: [number, number][]; gain_db: number };
  hiss: { color: string; amplitude: number; highpass_hz: number; lowpass_hz: number };
  vintage_bitrate: number;
  keep_bitrate: number;
}

/** [x_frac, drift_steps_px, period_s, phase_s, tone, base_alpha, min_wear] */
export type ScratchTrack = [number, number[], number, number, string, number, number];
/** [x_frac, y_frac, w_px, h_px, period_s, phase_s, tone, base_alpha] */
export type DustSpec = [number, number, number, number, number, number, string, number];
/** [colour as 0xRRGGBB text, alpha] */
export type FlashBand = [string, number];

/** One axis of the weave crop: `sin|cos(2*PI*t*frequency + depth*sin(2*PI*t*modulation_frequency))`. */
export interface WeaveAxis {
  frequency: number;
  depth: number;
  modulation_frequency: number;
}

export interface EngineConstants {
  resolutions: Record<string, [number, number]>;
  aspect_modes: AspectMode[];
  splice_flash_modes: SpliceFlashMode[];
  defaults: {
    resolution: string;
    aspect: AspectMode;
    fps: number;
    grain: number;
    border: boolean;
    wear: number;
    splice_flash: SpliceFlashMode;
    preview_start: number;
    preview_seconds: number | null;
    audio: AudioMode;
  };
  audio_modes: AudioMode[];
  audio: AudioConstants;
  halation_luts: Record<string, number[][]>;
  mono_mixers: Record<string, number[]>;
  ranges: { grain: [number, number]; wear: [number, number] };
  reference_short_edge: number;
  sprocket_aspect_ratio: number;
  scratch_tracks: ScratchTrack[];
  dust_specs: DustSpec[];
  /** Amplitudes are per unit of `flicker_strength`, in eq brightness (0-1) units. */
  flicker: { amplitude1: number; frequency1: number; amplitude2: number; frequency2: number };
  weave: { x: WeaveAxis; y: WeaveAxis };
  splice_flash: { duration: number; color_bands: FlashBand[]; mono_bands: FlashBand[] };
}

export const defaultStock: FilmStock = presetData.defaultStock;
export const stocks = presetData.stocks as StockPreset[];
export const engine = presetData.engine as unknown as EngineConstants;

export function getPreset(stock: FilmStock): StockPreset {
  const preset = stocks.find((candidate) => candidate.stock === stock);
  if (!preset) throw new Error(`Unknown film stock '${stock}'`);
  return preset;
}
