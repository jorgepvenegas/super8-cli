import { describe, expect, it, vi } from 'vitest';
import { pickAudioCodec } from './support';

const spec = { channels: 1, sampleRate: 44_100, bitrate: 128_000 };

describe('pickAudioCodec', () => {
  it('prefers AAC at the requested rate without a note', async () => {
    const canEncode = vi.fn(async () => true);
    expect(await pickAudioCodec(spec, canEncode)).toEqual({
      codec: 'aac',
      sampleRate: 44_100,
      note: null,
    });
    expect(canEncode).toHaveBeenCalledTimes(1);
    expect(canEncode).toHaveBeenCalledWith('aac', {
      numberOfChannels: 1,
      sampleRate: 44_100,
      bitrate: 128_000,
    });
  });

  it('falls back to Opus at 48 kHz and says so when AAC is unavailable', async () => {
    const canEncode = vi.fn(async (codec: string) => codec === 'opus');
    const choice = await pickAudioCodec(spec, canEncode);
    expect(choice).toMatchObject({ codec: 'opus', sampleRate: 48_000 });
    expect(choice.note).toMatch(/AAC.*Opus/);
    expect(canEncode).toHaveBeenLastCalledWith('opus', {
      numberOfChannels: 1,
      sampleRate: 48_000,
      bitrate: 128_000,
    });
  });

  it('exports video only, with a reason, when no audio codec can be encoded', async () => {
    const choice = await pickAudioCodec(spec, async () => false);
    expect(choice.codec).toBeNull();
    expect(choice.note).toMatch(/no audio track/);
  });
});
