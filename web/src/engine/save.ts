import { BufferTarget, StreamTarget, type StreamTargetChunk, type Target } from 'mediabunny';

/** Where an export is written: a file chosen by the user, or memory handed to a download. */
export interface SaveSink {
  target: Target;
  /** A streamed file cannot hold its metadata up front without buffering the whole MP4. */
  fastStart: false | 'in-memory';
  /** True when the MP4 is written to its file while it is encoded. */
  streamed: boolean;
  /** The finished MP4 for a download; null when it was already written to its file. */
  result(): Blob | null;
  /** Throws away a partly written file. */
  discard(): Promise<void>;
}

interface WritableFile {
  createWritable(): Promise<WritableStream<StreamTargetChunk> & { abort(): Promise<void> }>;
}

/** The part of `window.showSaveFilePicker` this module uses. */
export type SavePicker = (options: {
  suggestedName: string;
  types: { description: string; accept: Record<string, string[]> }[];
}) => Promise<WritableFile>;

export function bufferSink(): SaveSink {
  const target = new BufferTarget();
  return {
    target,
    fastStart: 'in-memory',
    streamed: false,
    result: () => new Blob([target.buffer!], { type: 'video/mp4' }),
    discard: async () => {},
  };
}

const browserPicker = (): SavePicker | undefined =>
  (globalThis as { showSaveFilePicker?: SavePicker }).showSaveFilePicker?.bind(globalThis);

/**
 * Streams to a file when the File System Access API is available, which asks the user where to
 * save and so must run from a click; otherwise buffers in memory for a download link. Rejects
 * with the picker's AbortError when the user dismisses the dialog.
 */
export async function chooseSaveTarget(
  suggestedName: string,
  picker: SavePicker | undefined = browserPicker(),
): Promise<SaveSink> {
  if (!picker) return bufferSink();
  const handle = await picker({
    suggestedName,
    types: [{ description: 'MP4 video', accept: { 'video/mp4': ['.mp4'] } }],
  });
  const writable = await handle.createWritable();
  return {
    target: new StreamTarget(writable),
    fastStart: false,
    streamed: true,
    result: () => null,
    discard: () => writable.abort().catch(() => {}),
  };
}
