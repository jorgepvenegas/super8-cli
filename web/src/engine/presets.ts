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
  monochrome_tint: Rgb | null;
  decade: string;
}

export const defaultStock: FilmStock = presetData.defaultStock;
export const stocks = presetData.stocks as StockPreset[];

export function getPreset(stock: FilmStock): StockPreset {
  const preset = stocks.find((candidate) => candidate.stock === stock);
  if (!preset) throw new Error(`Unknown film stock '${stock}'`);
  return preset;
}
