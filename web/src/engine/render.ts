import {
  ALL_FORMATS,
  AudioBufferSource,
  BlobSource,
  CanvasSource,
  Input,
  Mp4OutputFormat,
  Output,
  QUALITY_HIGH,
  VideoSampleSink,
} from 'mediabunny';
import {
  framingFor,
  outputFrameCount,
  outputSize,
  previewWindow,
  sourceTimeForSlot,
  type SourceGeometry,
} from './framing';
import { treatAudio, type TreatedAudio } from './audio';
import { createLookRenderer, type LookRenderer } from './gl';
import { frameLook, staticLook } from './look';
import {
  engine,
  getPreset,
  type AspectMode,
  type AudioMode,
  type FilmStock,
  type SpliceFlashMode,
} from './presets';
import { bufferSink, type SaveSink } from './save';
import { pickAudioCodec } from './support';

export interface RenderOptions {
  stock: FilmStock;
  resolution: string;
  aspect: AspectMode;
  fps: number;
  grain: number;
  border: boolean;
  wear: number;
  spliceFlash: SpliceFlashMode;
  previewStart: number;
  /** Rendered length in seconds, or null for everything after `previewStart`. */
  previewSeconds: number | null;
  audio: AudioMode;
}

export interface RenderProgress {
  /** Audio is decoded and treated before the first frame, and the MP4 is closed after the last. */
  phase: 'audio' | 'video' | 'finalizing';
  /** 0 to 1 within the phase. */
  fraction: number;
}

export interface RenderResult {
  /** The MP4, or null when it was streamed to the file the sink chose. */
  blob: Blob | null;
  /** Why the export has no audio or a different codec than AAC; null when audio is as requested. */
  audioNote: string | null;
}

/** The CLI's defaults (`RenderOptions()` in super8.models) for the given stock. */
export function defaultRenderOptions(stock: FilmStock): RenderOptions {
  const defaults = engine.defaults;
  return {
    stock,
    resolution: defaults.resolution,
    aspect: defaults.aspect,
    fps: defaults.fps,
    grain: defaults.grain,
    border: defaults.border,
    wear: defaults.wear,
    spliceFlash: defaults.splice_flash,
    previewStart: defaults.preview_start,
    previewSeconds: defaults.preview_seconds,
    audio: defaults.audio,
  };
}

const inRange = (value: number, [low, high]: [number, number]) =>
  Number.isFinite(value) && value >= low && value <= high;

/** Throws an Error naming the first invalid option, with the CLI's validation rules. */
export function validateRenderOptions(options: RenderOptions): void {
  getPreset(options.stock);
  if (!(options.resolution in engine.resolutions)) {
    throw new Error(
      `Unknown resolution '${options.resolution}'. Choose one of: ${Object.keys(engine.resolutions).join(', ')}.`,
    );
  }
  if (!engine.aspect_modes.includes(options.aspect)) {
    throw new Error(
      `Unknown aspect '${options.aspect}'. Choose one of: ${engine.aspect_modes.join(', ')}.`,
    );
  }
  if (!engine.splice_flash_modes.includes(options.spliceFlash)) {
    throw new Error(
      `Unknown splice flash '${options.spliceFlash}'. Choose one of: ${engine.splice_flash_modes.join(', ')}.`,
    );
  }
  if (!engine.audio_modes.includes(options.audio)) {
    throw new Error(
      `Unknown audio mode '${options.audio}'. Choose one of: ${engine.audio_modes.join(', ')}.`,
    );
  }
  if (!Number.isInteger(options.fps) || options.fps <= 0) {
    throw new Error(`fps must be a positive integer, got ${options.fps}.`);
  }
  if (!inRange(options.grain, engine.ranges.grain)) {
    throw new Error(
      `grain must be between ${engine.ranges.grain[0]} and ${engine.ranges.grain[1]}, got ${options.grain}.`,
    );
  }
  if (!inRange(options.wear, engine.ranges.wear)) {
    throw new Error(
      `wear must be between ${engine.ranges.wear[0]} and ${engine.ranges.wear[1]}, got ${options.wear}.`,
    );
  }
  if (!Number.isFinite(options.previewStart) || options.previewStart < 0) {
    throw new Error(`previewStart must be >= 0, got ${options.previewStart}.`);
  }
  if (
    options.previewSeconds !== null &&
    !(Number.isFinite(options.previewSeconds) && options.previewSeconds > 0)
  ) {
    throw new Error(`previewSeconds must be > 0 when set, got ${options.previewSeconds}.`);
  }
}

interface PreparedAudio {
  encoder: { source: AudioBufferSource; buffer: AudioBuffer } | null;
  note: string | null;
}

/**
 * Decodes the window of the source audio, treats it for `mode`, and picks its codec. Anything
 * that leaves the export without audio (no track, undecodable, no encoder) comes back as a `note`
 * so the page can say why; it never fails the render.
 */
async function prepareAudio(
  input: Input,
  mode: AudioMode,
  start: number,
  duration: number,
): Promise<PreparedAudio> {
  if (mode === 'silent') return { encoder: null, note: null };
  const track = await input.getPrimaryAudioTrack();
  if (!track) return { encoder: null, note: 'The source has no audio track.' };
  if (!(await track.canDecode())) {
    return { encoder: null, note: 'This browser cannot decode the source audio.' };
  }
  let treated: TreatedAudio;
  try {
    treated = await treatAudio(track, mode, start, duration);
  } catch (error) {
    return {
      encoder: null,
      note: `The source audio could not be decoded: ${error instanceof Error ? error.message : error}.`,
    };
  }
  const { buffer, bitrate } = treated;
  const choice = await pickAudioCodec({
    channels: buffer.numberOfChannels,
    sampleRate: buffer.sampleRate,
    bitrate,
  });
  if (choice.codec === null) return { encoder: null, note: choice.note };
  const source = new AudioBufferSource({
    codec: choice.codec,
    bitrate,
    transform: { sampleRate: choice.sampleRate },
  });
  return { encoder: { source, buffer }, note: choice.note };
}

export async function renderVideo(
  file: File,
  options: RenderOptions,
  onProgress: (progress: RenderProgress) => void,
  signal?: AbortSignal,
  sink: SaveSink = bufferSink(),
): Promise<RenderResult> {
  validateRenderOptions(options);
  const preset = getPreset(options.stock);
  const input = new Input({ source: new BlobSource(file), formats: ALL_FORMATS });
  const output = new Output({
    format: new Mp4OutputFormat({ fastStart: sink.fastStart }),
    target: sink.target,
  });
  let audioNote: string | null = null;
  let renderer: LookRenderer | undefined;
  try {
    const track = await input.getPrimaryVideoTrack();
    if (!track) throw new Error('The file has no video track');

    const geometry: SourceGeometry = {
      width: await track.getDisplayWidth(),
      height: await track.getDisplayHeight(),
      rotation: await track.getRotation(),
      flip: await track.getFlip(),
    };
    const [width, height] = outputSize(options.resolution, options.aspect, geometry);
    const look = staticLook(preset, options, width, height);
    const framing = framingFor(options.aspect, width, height, look.weave.margin, geometry);
    renderer = createLookRenderer(look, framing, geometry);

    const firstTimestamp = await track.getFirstTimestamp();
    const clipDuration = (await track.computeDuration()) - firstTimestamp;
    const window = previewWindow(clipDuration, options.previewStart, options.previewSeconds);
    const frameCount = outputFrameCount(window.duration, options.fps);
    const gridTimes = Array.from(
      { length: frameCount },
      (_, slot) => firstTimestamp + window.start + sourceTimeForSlot(slot, options.fps),
    );

    const source = new CanvasSource(renderer.canvas, { codec: 'avc', quality: QUALITY_HIGH });
    output.addVideoTrack(source, { frameRate: options.fps });
    if (options.audio !== 'silent') onProgress({ phase: 'audio', fraction: 0 });
    const audio = await prepareAudio(
      input,
      options.audio,
      firstTimestamp + window.start,
      window.duration,
    );
    signal?.throwIfAborted();
    if (audio.encoder) output.addAudioTrack(audio.encoder.source);
    await output.start();
    if (audio.encoder) await audio.encoder.source.add(audio.encoder.buffer);

    const sink = new VideoSampleSink(track);
    let index = 0;
    for await (const sample of sink.samplesAtTimestamps(gridTimes)) {
      if (signal?.aborted) throw new DOMException('Render cancelled', 'AbortError');
      if (sample) {
        try {
          const perFrame = frameLook(look, preset, options, window.duration, index / options.fps);
          renderer.draw(sample.toCanvasImageSource(), perFrame, index);
        } finally {
          sample.close();
        }
        await source.add(index / options.fps, 1 / options.fps);
      }
      index += 1;
      onProgress({ phase: 'video', fraction: index / frameCount });
    }
    onProgress({ phase: 'finalizing', fraction: 0 });
    await output.finalize();
    audioNote = audio.note;
  } catch (error) {
    // Aborting the file first keeps a cancelled export from leaving a partial MP4 behind.
    await sink.discard();
    await output.cancel();
    throw error;
  } finally {
    renderer?.dispose();
    input.dispose();
  }
  return { blob: sink.result(), audioNote };
}
