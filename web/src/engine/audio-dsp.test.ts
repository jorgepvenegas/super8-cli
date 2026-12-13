import { describe, expect, it } from 'vitest';
import { biquad, compand, pinkNoise, vintageChain } from './audio-dsp';
import { engine } from './presets';

const SAMPLE_RATE = engine.audio.sample_rate;
const db = (linear: number) => 20 * Math.log10(linear);

function sine(hz: number, seconds: number, amplitude = 0.5): Float32Array {
  const out = new Float32Array(Math.round(seconds * SAMPLE_RATE));
  for (let i = 0; i < out.length; i++)
    out[i] = amplitude * Math.sin((2 * Math.PI * hz * i) / SAMPLE_RATE);
  return out;
}

const rms = (samples: Float32Array, from = 0) => {
  let sum = 0;
  for (let i = from; i < samples.length; i++) sum += samples[i] * samples[i];
  return Math.sqrt(sum / (samples.length - from));
};

/** Magnitude (dB) of the bilinear-transform Butterworth pair, with the cutoff prewarped (RBJ). */
function butterworthDb(kind: 'highpass' | 'lowpass', hz: number, cutoffHz: number): number {
  const ratio =
    Math.tan((Math.PI * hz) / SAMPLE_RATE) / Math.tan((Math.PI * cutoffHz) / SAMPLE_RATE);
  const power = ratio ** 4;
  return 10 * Math.log10(kind === 'lowpass' ? 1 / (1 + power) : power / (1 + power));
}

describe('biquad', () => {
  const cutoff = 1000;
  it.each(['highpass', 'lowpass'] as const)('%s follows a 2-pole Butterworth', (kind) => {
    for (const factor of [0.5, 1, 2, 10]) {
      const tone = sine(cutoff * factor, 1);
      const filtered = biquad(tone, kind, cutoff, SAMPLE_RATE);
      const measured = db(rms(filtered, SAMPLE_RATE / 2) / rms(tone, SAMPLE_RATE / 2));
      expect(Math.abs(measured - butterworthDb(kind, cutoff * factor, cutoff))).toBeLessThan(0.5);
    }
  });
});

describe('compand', () => {
  // Static transfer before the +2 dB gain: input dB -> output dB. A constant input lets the
  // envelope settle on |x|, so the output level is the static curve.
  const transfer: [number, number][] = [
    [-80, -80],
    [-30, -20],
    [-10, -6],
    [0, -2],
  ];
  it.each(transfer)('maps %i dB to %i dB before gain', (inputDb, outputDb) => {
    const level = 10 ** (inputDb / 20);
    const settled = compand(
      new Float32Array(SAMPLE_RATE * 5).fill(level),
      SAMPLE_RATE,
      engine.audio.compand,
    );
    const measured = db(settled[settled.length - 1]) - engine.audio.compand.gain_db;
    expect(Math.abs(measured - outputDb)).toBeLessThan(0.5);
  });

  describe('envelope', () => {
    const { attack, decay } = engine.audio.compand;
    const [loud, quiet] = [0.5, 0.0316];
    const steady = (level: number) =>
      compand(new Float32Array(SAMPLE_RATE * 4).fill(level), SAMPLE_RATE, engine.audio.compand);
    const staticGain = (level: number) => steady(level)[SAMPLE_RATE * 4 - 1] / level;
    const lastGain = (out: Float32Array, level: number) => out[out.length - 1] / level;
    const run = (first: number, second: number, seconds: number) =>
      compand(
        Float32Array.from([
          ...new Float32Array(SAMPLE_RATE * 4).fill(first),
          ...new Float32Array(Math.round(seconds * SAMPLE_RATE)).fill(second),
        ]),
        SAMPLE_RATE,
        engine.audio.compand,
      );

    it('covers 1 - 1/e of a downward step after one decay time', () => {
      const envelope = quiet + (loud - quiet) * Math.exp(-1);
      expect(lastGain(run(loud, quiet, decay), quiet) / staticGain(envelope)).toBeCloseTo(1, 1);
    });

    it('covers 1 - 1/e of an upward step after one attack time', () => {
      const envelope = loud - (loud - quiet) * Math.exp(-1);
      expect(lastGain(run(quiet, loud, attack), loud) / staticGain(envelope)).toBeCloseTo(1, 1);
    });
  });
});

describe('pinkNoise', () => {
  // FFmpeg 9.0.2 measured with
  //   ffmpeg -f lavfi -i anoisesrc=color=pink:amplitude=0.012:sample_rate=44100:duration=20:seed=N
  //          -af astats -f null -
  // RMS level: seed 1 -52.598 dB, seed 2 -52.602 dB, seed 3 -52.748 dB (mean -52.65 dB).
  const FFMPEG_RMS = 10 ** (-52.65 / 20);
  it('has the RMS of FFmpeg anoisesrc pink noise within 10%', () => {
    const noise = pinkNoise(20 * SAMPLE_RATE, engine.audio.hiss.amplitude, 7);
    expect(Math.abs(rms(noise) / FFMPEG_RMS - 1)).toBeLessThan(0.1);
  });

  it('is deterministic for a fixed seed and differs between seeds', () => {
    expect(pinkNoise(1000, 0.012, 3)).toEqual(pinkNoise(1000, 0.012, 3));
    expect(pinkNoise(1000, 0.012, 3)).not.toEqual(pinkNoise(1000, 0.012, 4));
  });
});

describe('vintageChain', () => {
  const voice = sine(1000, 1);
  it('is deterministic for a fixed seed', () => {
    expect(vintageChain(voice, SAMPLE_RATE, 1)).toEqual(vintageChain(voice, SAMPLE_RATE, 1));
    expect(vintageChain(voice, SAMPLE_RATE, 1)).not.toEqual(vintageChain(voice, SAMPLE_RATE, 2));
  });

  it('keeps the input length and band-limits the voice', () => {
    const low = vintageChain(sine(50, 1), SAMPLE_RATE, 1);
    const mid = vintageChain(voice, SAMPLE_RATE, 1);
    expect(mid.length).toBe(voice.length);
    // 50 Hz sits well below the 220 Hz high-pass, so it is far quieter than a 1 kHz tone.
    expect(rms(low, SAMPLE_RATE / 2)).toBeLessThan(rms(mid, SAMPLE_RATE / 2) / 4);
  });
});
