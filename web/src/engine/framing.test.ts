import { describe, expect, it } from 'vitest';
import {
  displayToTexture,
  framingFor,
  outputFrameCount,
  outputSize,
  previewWindow,
  sourceTimeForSlot,
  weaveFor,
  weaveOffset,
} from './framing';
import type { AspectMode } from './presets';

// Expected values come from the Python CLI: resolve_output_dimensions over a MediaInfo of each size.
const DIMENSIONS: [number, number, AspectMode, string, [number, number]][] = [
  [1280, 720, 'crop', '480p', [640, 480]],
  [1280, 720, 'crop', '720p', [960, 720]],
  [1280, 720, 'crop', '1080p', [1440, 1080]],
  [1280, 720, 'pillarbox', '480p', [640, 480]],
  [1280, 720, 'pillarbox', '720p', [960, 720]],
  [1280, 720, 'pillarbox', '1080p', [1440, 1080]],
  [1280, 720, 'original', '480p', [854, 480]],
  [1280, 720, 'original', '720p', [1280, 720]],
  [1280, 720, 'original', '1080p', [1280, 720]],
  [720, 1280, 'crop', '480p', [640, 480]],
  [720, 1280, 'crop', '720p', [960, 720]],
  [720, 1280, 'crop', '1080p', [1440, 1080]],
  [720, 1280, 'pillarbox', '480p', [640, 480]],
  [720, 1280, 'pillarbox', '720p', [960, 720]],
  [720, 1280, 'pillarbox', '1080p', [1440, 1080]],
  [720, 1280, 'original', '480p', [480, 854]],
  [720, 1280, 'original', '720p', [720, 1280]],
  [720, 1280, 'original', '1080p', [720, 1280]],
  [640, 480, 'crop', '480p', [640, 480]],
  [640, 480, 'crop', '720p', [960, 720]],
  [640, 480, 'crop', '1080p', [1440, 1080]],
  [640, 480, 'pillarbox', '480p', [640, 480]],
  [640, 480, 'pillarbox', '720p', [960, 720]],
  [640, 480, 'pillarbox', '1080p', [1440, 1080]],
  [640, 480, 'original', '480p', [640, 480]],
  [640, 480, 'original', '720p', [640, 480]],
  [640, 480, 'original', '1080p', [640, 480]],
  [1920, 1080, 'crop', '480p', [640, 480]],
  [1920, 1080, 'crop', '720p', [960, 720]],
  [1920, 1080, 'crop', '1080p', [1440, 1080]],
  [1920, 1080, 'pillarbox', '480p', [640, 480]],
  [1920, 1080, 'pillarbox', '720p', [960, 720]],
  [1920, 1080, 'pillarbox', '1080p', [1440, 1080]],
  [1920, 1080, 'original', '480p', [854, 480]],
  [1920, 1080, 'original', '720p', [1280, 720]],
  [1920, 1080, 'original', '1080p', [1920, 1080]],
];

describe('outputSize', () => {
  it.each(DIMENSIONS)('%i x %i source, %s at %s', (width, height, aspect, resolution, expected) => {
    expect(outputSize(resolution, aspect, { width, height })).toEqual(expected);
  });

  it('rounds half-way sizes to the even neighbour like Python', () => {
    // 512 x 560 capped at 480 scales the height to 525, so round(262.5) * 2 is 524 in Python.
    expect(outputSize('480p', 'original', { width: 512, height: 560 })).toEqual([480, 524]);
  });

  it('rejects an unknown resolution', () => {
    expect(() => outputSize('4k', 'crop', { width: 640, height: 480 })).toThrow(
      'Unknown resolution',
    );
  });
});

describe('frame selection', () => {
  // Source frame shown in each output slot, read back from ffmpeg's fps filter on a clip whose
  // frame n has luma 3n.
  const FFMPEG_SELECTION: [number, number, number[]][] = [
    [30, 18, [0, 2, 4, 5, 7, 9, 10, 12, 14, 15, 17, 19, 20, 22, 24, 25, 27, 29, 30, 32]],
    [24, 18, [0, 1, 3, 4, 5, 7, 8, 9, 11, 12, 13, 15, 16, 17, 19, 20, 21, 23, 24, 25]],
  ];

  it.each(FFMPEG_SELECTION)(
    '%i fps to %i fps picks the frames ffmpeg picks',
    (from, to, expected) => {
      const lastFrameAtOrBefore = (time: number) => Math.floor(time * from + 1e-9);
      const picked = expected.map((_, slot) => lastFrameAtOrBefore(sourceTimeForSlot(slot, to)));
      expect(picked).toEqual(expected);
    },
  );

  it('emits round(duration * fps) frames', () => {
    expect(outputFrameCount(2, 18)).toBe(36);
    expect(outputFrameCount(0.5, 18)).toBe(9);
    expect(outputFrameCount(1, 24)).toBe(24);
  });
});

describe('previewWindow', () => {
  // Expected from _effective_clip_duration for a 10 s clip.
  it.each([
    [2, 3, 3],
    [9, 3, 1],
    [0, null, 10],
    [2, null, 8],
  ])('start %f, length %s gives %f s', (start, seconds, expected) => {
    expect(previewWindow(10, start, seconds)).toEqual({ start, duration: expected });
  });

  it('rejects a start past the end', () => {
    expect(() => previewWindow(10, 12, 3)).toThrow('past the end');
  });
});

describe('weaveOffset', () => {
  // [stock amplitude at size, width, height, [x at t=0, x at t=1], [y at t=0, y at t=1]], read from the
  // crop position of ffmpeg's crop filter on a coordinate-coded source with the CLI's own expression.
  it.each([
    [3.2, 960, 720, [4, 0], [6, 2]],
    [2.4, 960, 720, [2, 0], [4, 2]],
    [1.1, 640, 480, [0, 0], [2, 0]],
  ] as const)('amplitude %f at %i x %i', (stockAmplitude, width, height, xs, ys) => {
    const weave = weaveFor(stockAmplitude, Math.min(width, height) / 720);
    expect([weaveOffset(weave, 0)[0], weaveOffset(weave, 1)[0]]).toEqual(xs);
    expect([weaveOffset(weave, 0)[1], weaveOffset(weave, 1)[1]]).toEqual(ys);
  });

  it('uses no margin when the amplitude is zero', () => {
    expect(weaveOffset(weaveFor(0, 1), 0.5)).toEqual([0, 0]);
  });
});

describe('framingFor', () => {
  it('centre-crops a 16:9 source onto 4:3', () => {
    const framing = framingFor('crop', 640, 480, 0, { width: 1280, height: 720 });
    expect([framing.imageWidth, framing.imageHeight]).toEqual([853, 480]);
    expect(framing.originX).toBe(-106);
    expect(framing.originY).toBe(0);
  });

  it('centres a 16:9 source with bars on 4:3 when pillarboxing', () => {
    const framing = framingFor('pillarbox', 640, 480, 0, { width: 1280, height: 720 });
    expect([framing.imageWidth, framing.imageHeight]).toEqual([640, 360]);
    expect([framing.originX, framing.originY]).toEqual([0, 60]);
  });

  it('stretches the whole source over the margin for original', () => {
    const framing = framingFor('original', 854, 480, 2, { width: 1280, height: 720 });
    expect([framing.overscaledWidth, framing.imageWidth, framing.originX]).toEqual([858, 858, 0]);
  });
});

describe('displayToTexture', () => {
  const apply = (m: number[], u: number, v: number) => [
    m[0] * u + m[1] * v + m[2],
    m[3] * u + m[4] * v + m[5],
  ];

  it('maps the display top-left of a clockwise-rotated frame to the source bottom-left', () => {
    expect(apply(displayToTexture(90, false), 0, 0)).toEqual([0, 1]);
    expect(apply(displayToTexture(270, false), 0, 0)).toEqual([1, 0]);
    expect(apply(displayToTexture(180, false), 0, 0)).toEqual([1, 1]);
  });

  it('flips after rotating', () => {
    expect(apply(displayToTexture(0, true), 0, 0)).toEqual([1, 0]);
    expect(apply(displayToTexture(90, true), 0, 0)).toEqual([0, 0]);
  });
});
