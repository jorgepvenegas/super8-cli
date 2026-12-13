import { describe, expect, it } from 'vitest';
import {
  borderGeometry,
  eqFor,
  flickerBrightness,
  gradeFor,
  grainFor,
  halationFor,
  spliceFlashAt,
  unsharpFor,
  vignetteAngle,
  wearBoxes,
} from './look';
import { getPreset, stocks, type SpliceFlashMode } from './presets';
import presetData from '../presets.json';

// Expected values below come from the Python CLI (super8.filtergraph builders), with FFmpeg
// expressions evaluated at the listed times; none are computed by the code under test.

describe('unsharpFor', () => {
  // [scale, softness, matrix, luma amount, chroma amount] from _build_unsharp_filter.
  it.each([
    [480 / 720, 1.55, 3, -0.54, -3.1e-1],
    [1.0, 0.65, 5, -0.23, -0.13],
    [1.5, 1.0, 7, -0.35, -0.2],
    [0.75, 1.25, 5, -0.44, -0.25],
  ])('scale %f softness %f', (scale, softness, size, luma, chroma) => {
    expect(unsharpFor(scale, softness)).toEqual({
      size,
      lumaAmount: luma,
      chromaAmount: chroma,
    });
  });

  it('blurs nothing when softness is zero', () => {
    expect(unsharpFor(1, 0)).toMatchObject({ lumaAmount: 0, chromaAmount: 0 });
  });
});

describe('grainFor', () => {
  // [stock, grain option, luma strength, chroma strength] from _build_grain_filter.
  it.each([
    ['kodachrome', 1, 18, 6],
    ['kodachrome', 2, 36, 12],
    ['trix', 1, 28, 0],
    ['vision3_50d', 0.5, 4, 1],
    ['kodachrome', 0, 0, 0],
  ])('%s at grain %f', (stock, grain, luma, chroma) => {
    expect(grainFor(getPreset(stock), grain)).toEqual({ luma, chroma });
  });
});

describe('flickerBrightness', () => {
  // [strength, [time, eq brightness]] from the CLI's flicker expression.
  it.each([
    [
      1.85,
      [
        [0, 0],
        [0.05, 0.01510953296136822],
        [0.3, -0.0008787275738132063],
        [1, 0.029740022142880435],
      ],
    ],
    [
      0.55,
      [
        [0, 0],
        [0.05, 0.005069330698806704],
        [0.3, -0.0009567412080653706],
        [1, 0.009008536623235959],
      ],
    ],
  ])('strength %f', (strength, samples) => {
    for (const [t, expected] of samples) {
      expect(flickerBrightness(strength as number, t)).toBeCloseTo(expected, 9);
    }
  });

  it('is off for a stock without flicker', () => {
    expect(flickerBrightness(0, 0.05)).toBe(0);
  });
});

describe('wearBoxes', () => {
  // [x, y, width, height or 'ih', tone, alpha] for the drawboxes enabled at each time.
  type Expected = [number, number, number, number | 'ih', string, number];
  const summarise = (boxes: ReturnType<typeof wearBoxes>, height: number) =>
    boxes.map((b) => [
      b.x0,
      b.y0,
      b.x1 - b.x0,
      b.y1 - b.y0 === height ? 'ih' : b.y1 - b.y0,
      b.rgb[0] === 255 ? 'white' : 'black',
      b.alpha,
    ]);
  const cases: [number, number, number, number, [number, Expected[]][]][] = [
    [
      1,
      960,
      720,
      18,
      [
        [0, [[230, 158, 3, 3, 'white', 0.68]]],
        [
          0.21,
          [
            [298, 0, 1, 'ih', 'white', 0.36],
            [653, 245, 2, 2, 'black', 0.64],
          ],
        ],
        [0.41, [[442, 511, 5, 2, 'white', 0.6]]],
        [
          0.62,
          [
            [701, 0, 1, 'ih', 'black', 0.4],
            [699, 0, 1, 'ih', 'black', 0.4],
          ],
        ],
        [0.88, [[498, 0, 1, 'ih', 'white', 0.32]]],
        [
          1.08,
          [
            [500, 0, 1, 'ih', 'white', 0.32],
            [502, 0, 1, 'ih', 'white', 0.32],
            [653, 245, 2, 2, 'black', 0.64],
            [614, 619, 4, 2, 'black', 0.6],
          ],
        ],
      ],
    ],
    [
      0.5,
      640,
      480,
      24,
      [
        [0, [[154, 106, 2, 2, 'white', 0.49]]],
        [
          0.21,
          [
            [200, 0, 1, 'ih', 'white', 0.24],
            [435, 163, 1, 1, 'black', 0.46],
          ],
        ],
        [0.42, [[469, 0, 1, 'ih', 'black', 0.27]]],
        [0.63, [[466, 0, 1, 'ih', 'black', 0.27]]],
        [1.05, [[435, 163, 1, 1, 'black', 0.46]]],
        [1.26, [[390, 91, 3, 2, 'black', 0.44]]],
      ],
    ],
  ];

  it.each(cases)('wear %f at %i x %i, %i fps', (wear, width, height, fps, samples) => {
    const scale = Math.min(width, height) / 720;
    for (const [t, expected] of samples) {
      expect(summarise(wearBoxes(wear, fps, width, height, scale, t), height), `t=${t}`).toEqual(
        expected,
      );
    }
  });

  it('draws nothing at zero wear', () => {
    expect(wearBoxes(0, 18, 960, 720, 1, 0.21)).toEqual([]);
  });

  it('moves the clock by the preview timestamp offset', () => {
    const atZero = wearBoxes(1, 18, 960, 720, 1, 0);
    expect(wearBoxes(1, 18, 960, 720, 1, 0.21, 0)).not.toEqual(atZero);
    expect(wearBoxes(1, 18, 960, 720, 1, 0, 0.21)).toEqual(wearBoxes(1, 18, 960, 720, 1, 0.21));
  });
});

describe('spliceFlashAt', () => {
  // [mode, neutral monochrome, clip seconds, [time, eq brightness, [band colour, alpha][]]]
  const cases: [SpliceFlashMode, boolean, number, [number, number, [string, number][]][]][] = [
    [
      'start',
      false,
      2,
      [
        [0, 0.48, [['FFF4DC', 0.62]]],
        [0.05, 0.39428571428571424, [['FFF4DC', 0.62]]],
        [0.1, 0.30857142857142855, [['FFD998', 0.38]]],
        [0.2, 0.13714285714285712, [['FFC06E', 0.18]]],
        [1, 0, []],
      ],
    ],
    [
      'end',
      false,
      2,
      [
        [0, 0, []],
        [1.75, 0.05142857142857147, [['FFC06E', 0.18]]],
        [1.9, 0.30857142857142844, [['FFD998', 0.38]]],
        [1.98, 0.4457142857142857, [['FFF4DC', 0.62]]],
      ],
    ],
    [
      'both',
      true,
      2,
      [
        [0, 0.48, [['FFFFFF', 0.62]]],
        [0.1, 0.30857142857142855, [['FFFFFF', 0.38]]],
        [1, 0, []],
        [1.9, 0.30857142857142844, [['FFFFFF', 0.38]]],
      ],
    ],
    // A 0.4 s clip halves the flash length, so head and tail overlap in the middle.
    [
      'both',
      false,
      0.4,
      [
        [0.05, 0.36, [['FFF4DC', 0.62]]],
        [0.2, 0, [['FFC06E', 0.18]]],
        [0.15, 0.12, [['FFC06E', 0.18]]],
        [0.38, 0.432, [['FFF4DC', 0.62]]],
      ],
    ],
  ];

  it.each(cases)('%s flash, neutral mono %s, %f s clip', (mode, mono, seconds, samples) => {
    for (const [t, brightness, bands] of samples) {
      const flash = spliceFlashAt(mode, mono, seconds, 640, 480, t);
      expect(flash.brightness, `brightness at ${t}`).toBeCloseTo(brightness, 9);
      expect(
        flash.bands.map((b) => [
          `${b.rgb
            .map((c) => c.toString(16).padStart(2, '0'))
            .join('')
            .toUpperCase()}`,
          b.alpha,
        ]),
        `bands at ${t}`,
      ).toEqual(bands);
    }
  });

  it('covers the whole frame with each band', () => {
    const [band] = spliceFlashAt('start', false, 2, 640, 480, 0).bands;
    expect([band.x0, band.y0, band.x1, band.y1]).toEqual([0, 0, 640, 480]);
  });

  it('has no end flash when the clip length is unknown', () => {
    expect(spliceFlashAt('end', false, null, 640, 480, 1.9).bands).toEqual([]);
  });
});

describe('borderGeometry', () => {
  // [width, height, mono, sprocket x, sprocket y, sprocket feather, gate x, gate y, gate radius - feather / 2]
  // read from the clip() bounds in the CLI's geq mask expressions (bounds are inset by the corner radius).
  it.each([
    [960, 720, false, [27, 59], [337, 382], 1.5, [106, 915], [52, 668], 23.75],
    [1280, 720, false, [27, 59], [337, 382], 1.5, [106, 1235], [52, 668], 23.75],
    [640, 480, true, [18, 39], [225, 254], 1, [71, 610], [35, 445], 16.17],
    [720, 1280, false, [27, 59], [617, 662], 1.5, [106, 675], [52, 1228], 23.75],
  ] as const)('%i x %i', (width, height, mono, spx, spy, spFeather, gx, gy, gateEdge) => {
    const { gate, sprocket, sprocketColor } = borderGeometry(width, height, mono);
    expect([sprocket.x0 + sprocket.radius, sprocket.x1 - sprocket.radius]).toEqual(spx);
    expect([sprocket.y0 + sprocket.radius, sprocket.y1 - sprocket.radius]).toEqual(spy);
    expect(sprocket.feather).toBeCloseTo(spFeather, 2);
    expect([gate.x0 + gate.radius, gate.x1 - gate.radius]).toEqual(gx);
    expect([gate.y0 + gate.radius, gate.y1 - gate.radius]).toEqual(gy);
    expect(gate.radius - gate.feather / 2).toBeCloseTo(gateEdge, 2);
    expect(sprocketColor).toEqual(mono ? [225, 225, 225] : [235, 224, 205]);
  });
});

describe('stock-derived settings', () => {
  it('takes every colour-stock grade setting from presets.json', () => {
    expect(stocks).toHaveLength(17);
    for (const raw of presetData.stocks.filter((s) => !s.monochrome)) {
      const grade = gradeFor(getPreset(raw.stock));
      expect(grade.shadows).toEqual(raw.shadows_rgb);
      expect(grade.midtones).toEqual(raw.midtones_rgb);
      expect(grade.highlights).toEqual(raw.highlights_rgb);
      expect(eqFor(getPreset(raw.stock))).toEqual({
        contrast: raw.contrast,
        brightness: raw.brightness,
        saturation: raw.saturation,
        gamma: raw.gamma,
      });
    }
  });

  it('uses the CLI mixer rows for monochrome stocks, tinted or not', () => {
    // colorchannelmixer rows from _build_rgb_grade_filter, printed to three decimals.
    expect(gradeFor(getPreset('plusx')).mixer).toEqual([
      0.32, 0.56, 0.12, 0.32, 0.56, 0.12, 0.32, 0.56, 0.12,
    ]);
    expect(gradeFor(getPreset('nitrate')).mixer).toEqual([
      0.365, 0.638, 0.137, 0.307, 0.538, 0.115, 0.23, 0.403, 0.086,
    ]);
  });

  it('takes halation thresholds from a stock LUT or from the CLI default', () => {
    // sigma = radius * scale printed to two decimals; 480p scale is 2/3.
    expect(halationFor(getPreset('nitrate'), 480 / 720)).toEqual({
      strength: 0.32,
      sigma: 8.67,
      thresholds: [180, 195, 220],
      gains: [2.5, 2, 1.1],
    });
    expect(halationFor(getPreset('kodachrome'), 1)).toMatchObject({
      thresholds: [170, 200, 230],
      gains: [2.8, 1.6, 0.7],
    });
    expect(halationFor(getPreset('plusx'), 1)).toMatchObject({ thresholds: [190, 190, 190] });
  });

  it('prints the vignette angle to three decimals', () => {
    expect(vignetteAngle(getPreset('nitrate'))).toBe(0.72);
  });
});
