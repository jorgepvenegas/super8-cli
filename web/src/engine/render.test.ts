import { describe, expect, it } from 'vitest';
import { defaultRenderOptions, validateRenderOptions, type RenderOptions } from './render';

describe('defaultRenderOptions', () => {
  it('matches the CLI defaults of super8.models.RenderOptions', () => {
    expect(defaultRenderOptions('plusx')).toEqual({
      stock: 'plusx',
      resolution: '720p',
      aspect: 'crop',
      fps: 18,
      grain: 1,
      border: true,
      wear: 0,
      spliceFlash: 'none',
      previewStart: 0,
      previewSeconds: null,
      audio: 'vintage',
    });
  });
});

describe('validateRenderOptions', () => {
  const valid = defaultRenderOptions('kodachrome');
  const withChange = (change: Partial<RenderOptions>) => ({ ...valid, ...change });

  it('accepts the defaults and the range boundaries', () => {
    expect(() => validateRenderOptions(valid)).not.toThrow();
    expect(() => validateRenderOptions(withChange({ grain: 0, wear: 1 }))).not.toThrow();
    expect(() =>
      validateRenderOptions(withChange({ grain: 2, previewSeconds: 0.1 })),
    ).not.toThrow();
  });

  it.each([
    [{ stock: 'sepia' }, 'Unknown film stock'],
    [{ resolution: '4k' }, 'Unknown resolution'],
    [{ aspect: 'stretch' as never }, 'Unknown aspect'],
    [{ spliceFlash: 'middle' as never }, 'Unknown splice flash'],
    [{ audio: 'loud' as never }, 'Unknown audio mode'],
    [{ fps: 0 }, 'fps must be a positive integer'],
    [{ fps: 18.5 }, 'fps must be a positive integer'],
    [{ grain: 2.01 }, 'grain must be between 0 and 2'],
    [{ grain: Number.NaN }, 'grain must be between'],
    [{ wear: -0.1 }, 'wear must be between 0 and 1'],
    [{ previewStart: -1 }, 'previewStart must be >= 0'],
    [{ previewSeconds: 0 }, 'previewSeconds must be > 0'],
  ])('rejects %j', (change, message) => {
    expect(() => validateRenderOptions(withChange(change))).toThrow(message);
  });
});
