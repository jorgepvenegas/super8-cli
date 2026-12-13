import { StreamTarget } from 'mediabunny';
import { describe, expect, it, vi } from 'vitest';
import { chooseSaveTarget, type SavePicker } from './save';

function stubPicker() {
  const abort = vi.fn(async () => {});
  const writable = Object.assign(new WritableStream(), { abort });
  const picker = vi.fn(async () => ({ createWritable: async () => writable }));
  return { picker: picker as unknown as SavePicker, pick: picker, abort };
}

describe('chooseSaveTarget', () => {
  it('buffers in memory when the browser has no save picker', async () => {
    const sink = await chooseSaveTarget('clip.mp4', undefined);
    expect(sink.streamed).toBe(false);
    expect(sink.fastStart).toBe('in-memory');
  });

  it('streams to the chosen file without holding the MP4 in memory', async () => {
    const { picker, pick } = stubPicker();
    const sink = await chooseSaveTarget('clip.mp4', picker);
    expect(sink.streamed).toBe(true);
    expect(sink.fastStart).toBe(false);
    expect(sink.target).toBeInstanceOf(StreamTarget);
    expect(sink.result()).toBeNull();
    expect(pick).toHaveBeenCalledWith(expect.objectContaining({ suggestedName: 'clip.mp4' }));
  });

  it('passes on the dismissal of the picker', async () => {
    const dismissed = new DOMException('The user aborted a request.', 'AbortError');
    const picker = (async () => {
      throw dismissed;
    }) as SavePicker;
    await expect(chooseSaveTarget('clip.mp4', picker)).rejects.toBe(dismissed);
  });

  it('discards a streamed file by aborting its writable', async () => {
    const { picker, abort } = stubPicker();
    const sink = await chooseSaveTarget('clip.mp4', picker);
    await sink.discard();
    expect(abort).toHaveBeenCalledOnce();
  });
});
