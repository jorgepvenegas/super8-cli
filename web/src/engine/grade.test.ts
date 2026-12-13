import { describe, expect, it } from 'vitest';
import { applyGrade, gradeUniforms } from './grade';
import { getPreset, stocks } from './presets';
import presetData from '../presets.json';

describe('gradeUniforms', () => {
  it('has 17 stocks and takes every colour-stock uniform from presets.json', () => {
    expect(stocks).toHaveLength(17);
    for (const raw of presetData.stocks.filter((s) => !s.monochrome)) {
      const u = gradeUniforms(getPreset(raw.stock));
      expect(u.shadows).toEqual(raw.shadows_rgb);
      expect(u.midtones).toEqual(raw.midtones_rgb);
      expect(u.highlights).toEqual(raw.highlights_rgb);
      expect([u.contrast, u.brightness, u.saturation, u.gamma]).toEqual([
        raw.contrast,
        raw.brightness,
        raw.saturation,
        raw.gamma,
      ]);
    }
  });

  it('uses an equal-row luma mixer for untinted monochrome stocks', () => {
    const { mixer } = gradeUniforms(getPreset('plusx'));
    const row = [0.32, 0.56, 0.12];
    expect(mixer).toEqual([...row, ...row, ...row]);
  });

  it('scales each mixer row by the tint for tinted monochrome stocks', () => {
    const preset = getPreset('nitrate');
    const [tr, tg, tb] = preset.monochrome_tint!;
    const { mixer } = gradeUniforms(preset);
    expect(mixer[0]).toBeCloseTo(0.32 * tr);
    expect(mixer[4]).toBeCloseTo(0.56 * tg);
    expect(mixer[8]).toBeCloseTo(0.12 * tb);
  });
});

describe('applyGrade', () => {
  it('reproduces the FFmpeg colorbalance midtone shift for mid-gray', () => {
    // Neutral contrast/gamma isolates colorbalance: at l=0.5 only the midtone weight (0.7) applies.
    const base = gradeUniforms(getPreset('kodachrome'));
    const u = { ...base, contrast: 1, brightness: 0, saturation: 1, gamma: 1 };
    const [r, g, b] = applyGrade([0.5, 0.5, 0.5], u);
    expect(r).toBeCloseTo(0.5 + 0.075 * 0.7, 2);
    expect(g).toBeCloseTo(0.5 + 0.022 * 0.7, 2);
    expect(b).toBeCloseTo(0.5 - 0.07 * 0.7, 2);
  });

  it('gives Kodachrome a warm cast on neutral gray', () => {
    const [r, , b] = applyGrade([0.5, 0.5, 0.5], gradeUniforms(getPreset('kodachrome')));
    expect(r).toBeGreaterThan(b);
  });
});
