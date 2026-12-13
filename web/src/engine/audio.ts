import { AudioSampleSink, type InputAudioTrack } from 'mediabunny';
import { vintageChain } from './audio-dsp';
import { engine, type AudioMode } from './presets';

// Fixed so a given clip always gets the same hiss.
const HISS_SEED = 1;

export interface TreatedAudio {
  buffer: AudioBuffer;
  bitrate: number;
}

/** The source audio over [start, start + duration) seconds as planar float channels. */
async function decodeWindow(track: InputAudioTrack, start: number, duration: number) {
  const sampleRate = await track.getSampleRate();
  const channels = Array.from(
    { length: await track.getNumberOfChannels() },
    () => new Float32Array(Math.round(duration * sampleRate)),
  );
  const sink = new AudioSampleSink(track);
  for await (const sample of sink.samples(start, start + duration)) {
    try {
      // Decoded packets straddle the window edges, so copy only the frames inside it.
      const offset = Math.round((sample.timestamp - start) * sampleRate);
      const from = Math.max(0, -offset);
      const to = Math.min(sample.numberOfFrames, channels[0].length - offset);
      if (to <= from) continue;
      const planes = channels.map((destination, plane) => {
        const frames = new Float32Array(sample.numberOfFrames);
        sample.copyTo(frames, { planeIndex: plane, format: 'f32-planar' });
        return { destination, frames };
      });
      for (const { destination, frames } of planes) {
        destination.set(frames.subarray(from, to), offset + from);
      }
    } finally {
      sample.close();
    }
  }
  return { channels, sampleRate };
}

/** Resamples every channel to `sampleRate` with the browser's own converter. */
async function resample(channels: Float32Array[], from: number, sampleRate: number) {
  if (from === sampleRate) return channels;
  const source = new AudioBuffer({
    length: channels[0].length,
    numberOfChannels: channels.length,
    sampleRate: from,
  });
  channels.forEach((data, index) => source.copyToChannel(data as Float32Array<ArrayBuffer>, index));
  const length = Math.round((channels[0].length * sampleRate) / from);
  const context = new OfflineAudioContext(channels.length, length, sampleRate);
  const node = context.createBufferSource();
  node.buffer = source;
  node.connect(context.destination);
  node.start();
  const rendered = await context.startRendering();
  return channels.map((_, index) => rendered.getChannelData(index));
}

/**
 * Sums the channels at 1/sqrt(n) each, which for stereo is the -3 dB per channel that FFmpeg's
 * swresample applies (WebAudio's own downmix uses 1/2 and would sit 3 dB lower than the CLI).
 */
function downmixToMono(channels: Float32Array[]): Float32Array {
  const mono = new Float32Array(channels[0].length);
  const gain = 1 / Math.sqrt(channels.length);
  for (const data of channels) {
    for (let i = 0; i < mono.length; i++) mono[i] += data[i] * gain;
  }
  return mono;
}

/**
 * Decodes the window of the source audio and applies `mode`: `vintage` is the CLI's mono 44.1 kHz
 * band-limited, compressed and hissed chain; `keep` is the source audio unchanged.
 */
export async function treatAudio(
  track: InputAudioTrack,
  mode: Exclude<AudioMode, 'silent'>,
  start: number,
  duration: number,
): Promise<TreatedAudio> {
  const { channels, sampleRate } = await decodeWindow(track, start, duration);
  if (mode === 'keep') {
    const buffer = new AudioBuffer({
      length: channels[0].length,
      numberOfChannels: channels.length,
      sampleRate,
    });
    channels.forEach((data, index) =>
      buffer.copyToChannel(data as Float32Array<ArrayBuffer>, index),
    );
    return { buffer, bitrate: engine.audio.keep_bitrate };
  }
  const resampled = await resample(channels, sampleRate, engine.audio.sample_rate);
  const mono = downmixToMono(resampled);
  const treated = vintageChain(mono, engine.audio.sample_rate, HISS_SEED);
  const buffer = new AudioBuffer({
    length: treated.length,
    numberOfChannels: 1,
    sampleRate: engine.audio.sample_rate,
  });
  buffer.copyToChannel(treated as Float32Array<ArrayBuffer>, 0);
  return { buffer, bitrate: engine.audio.vintage_bitrate };
}
