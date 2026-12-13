import { canEncodeAudio } from 'mediabunny';

type AudioEncodeProbe = { numberOfChannels: number; sampleRate: number; bitrate: number };

const AVC_HIGH_L4 = 'avc1.640028';

/** Returns the names of required browser features that are missing; empty when supported. */
export async function findMissingFeatures(width: number, height: number): Promise<string[]> {
  const missing: string[] = [];
  if (typeof VideoDecoder === 'undefined') missing.push('WebCodecs VideoDecoder');
  if (typeof VideoEncoder === 'undefined') {
    missing.push('WebCodecs VideoEncoder');
  } else {
    const { supported } = await VideoEncoder.isConfigSupported({
      codec: AVC_HIGH_L4,
      width,
      height,
    });
    if (!supported) missing.push(`H.264 encoding at ${width}x${height}`);
  }
  if (typeof OffscreenCanvas === 'undefined' || !new OffscreenCanvas(1, 1).getContext('webgl2')) {
    missing.push('WebGL2 on OffscreenCanvas');
  }
  return missing;
}

export type AudioCodecChoice =
  | { codec: 'aac' | 'opus'; sampleRate: number; note: string | null }
  | { codec: null; note: string };

// WebCodecs' Opus encoder takes 48 kHz (among a few other rates), not the CLI's 44.1 kHz.
const OPUS_SAMPLE_RATE = 48_000;

/**
 * Picks the audio codec for an MP4 export: AAC when the browser can encode it, else Opus, else
 * none. `note` says why when the choice is not plain AAC, so the page can show it.
 */
export async function pickAudioCodec(
  spec: { channels: number; sampleRate: number; bitrate: number },
  canEncode: (
    codec: 'aac' | 'opus',
    options: AudioEncodeProbe,
  ) => Promise<boolean> = canEncodeAudio,
): Promise<AudioCodecChoice> {
  const { channels, sampleRate, bitrate } = spec;
  if (await canEncode('aac', { numberOfChannels: channels, sampleRate, bitrate })) {
    return { codec: 'aac', sampleRate, note: null };
  }
  if (
    await canEncode('opus', { numberOfChannels: channels, sampleRate: OPUS_SAMPLE_RATE, bitrate })
  ) {
    return {
      codec: 'opus',
      sampleRate: OPUS_SAMPLE_RATE,
      note: 'This browser cannot encode AAC, so the audio is Opus in MP4.',
    };
  }
  return {
    codec: null,
    note: 'This browser cannot encode AAC or Opus audio, so the export has no audio track.',
  };
}
