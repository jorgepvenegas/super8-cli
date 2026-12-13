import { engine, type AudioConstants } from './presets';

/** Normalised RBJ biquad coefficients (a0 = 1), as libavfilter's af_biquads builds them. */
interface Biquad {
  b0: number;
  b1: number;
  b2: number;
  a1: number;
  a2: number;
}

// highpass/lowpass use width_type "q" with width 0.707, i.e. Q = 1/sqrt(2) (a Butterworth pair).
const BUTTERWORTH_Q = Math.SQRT1_2;

export function biquadCoefficients(
  kind: 'highpass' | 'lowpass',
  cutoffHz: number,
  sampleRate: number,
): Biquad {
  const w0 = (2 * Math.PI * cutoffHz) / sampleRate;
  const cos = Math.cos(w0);
  const alpha = Math.sin(w0) / (2 * BUTTERWORTH_Q);
  const a0 = 1 + alpha;
  const sign = kind === 'lowpass' ? 1 : -1;
  const b0 = (1 - sign * cos) / 2;
  return {
    b0: b0 / a0,
    b1: (sign * (1 - sign * cos)) / a0,
    b2: b0 / a0,
    a1: (-2 * cos) / a0,
    a2: (1 - alpha) / a0,
  };
}

export function biquad(
  input: Float32Array,
  kind: 'highpass' | 'lowpass',
  cutoffHz: number,
  sampleRate: number,
): Float32Array {
  const { b0, b1, b2, a1, a2 } = biquadCoefficients(kind, cutoffHz, sampleRate);
  const out = new Float32Array(input.length);
  let x1 = 0;
  let x2 = 0;
  let y1 = 0;
  let y2 = 0;
  for (let i = 0; i < input.length; i++) {
    const x = input[i];
    const y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2;
    x2 = x1;
    x1 = x;
    y2 = y1;
    y1 = y;
    out[i] = y;
  }
  return out;
}

interface Segment {
  x: number;
  y: number;
  a: number;
  b: number;
}

const LN10_OVER_20 = Math.LN10 / 20;
// FFmpeg's default soft-knee, which the CLI's compand call leaves unset.
const SOFT_KNEE_DB = 0.01;

/**
 * Builds the compand transfer curve exactly as libavfilter's af_compand.c `config_output` does:
 * segments hold (input, output - input) in natural-log units with a quadratic knee before each point.
 */
function compandSegments(points: [number, number][], gainDb: number): Segment[] {
  const radius = SOFT_KNEE_DB * LN10_OVER_20;
  const segmentCount = (points.length + 4) * 2;
  const segments: Segment[] = Array.from({ length: segmentCount }, () => ({
    x: 0,
    y: 0,
    a: 0,
    b: 0,
  }));
  points.forEach(([x, y], i) => {
    segments[2 * (i + 1)].x = x;
    segments[2 * (i + 1)].y = y - x;
  });

  let count = points.length;
  if (segments[2 * count].x !== 0) count++;
  segments[0].x = segments[2].x - 2 * SOFT_KNEE_DB;
  segments[0].y = segments[2].y;
  count++;

  // Join adjacent collinear segments.
  for (let i = 2; i < count; i++) {
    const g1 =
      (segments[2 * (i - 1)].y - segments[2 * (i - 2)].y) *
      (segments[2 * i].x - segments[2 * (i - 1)].x);
    const g2 =
      (segments[2 * i].y - segments[2 * (i - 1)].y) *
      (segments[2 * (i - 1)].x - segments[2 * (i - 2)].x);
    if (Math.abs(g1 - g2) !== 0) continue;
    count--;
    i--;
    for (let j = i; j < count; j++) segments[2 * j] = { ...segments[2 * (j + 1)] };
  }

  for (let i = 0; i < segmentCount; i += 2) {
    segments[i].y += gainDb;
    segments[i].x *= LN10_OVER_20;
    segments[i].y *= LN10_OVER_20;
  }

  for (let i = 4; i < segmentCount; i += 2) {
    const l0 = segments[i];
    const l2 = segments[i - 2];
    const l3 = segments[i - 3];
    const l4 = segments[i - 4];
    l4.a = 0;
    l4.b = (l2.y - l4.y) / (l2.x - l4.x);
    l2.a = 0;
    l2.b = (l0.y - l2.y) / (l0.x - l2.x);

    let theta = Math.atan2(l2.y - l4.y, l2.x - l4.x);
    let len = Math.hypot(l2.x - l4.x, l2.y - l4.y);
    let r = Math.min(radius, len);
    l3.x = l2.x - r * Math.cos(theta);
    l3.y = l2.y - r * Math.sin(theta);

    theta = Math.atan2(l0.y - l2.y, l0.x - l2.x);
    len = Math.hypot(l0.x - l2.x, l0.y - l2.y);
    r = Math.min(radius, len / 2);
    const x = l2.x + r * Math.cos(theta);
    const y = l2.y + r * Math.sin(theta);

    const cx = (l3.x + l2.x + x) / 3;
    const cy = (l3.y + l2.y + y) / 3;
    l2.x = x;
    l2.y = y;

    const in1 = cx - l3.x;
    const out1 = cy - l3.y;
    const in2 = l2.x - l3.x;
    const out2 = l2.y - l3.y;
    l3.a = (out2 / in2 - out1 / in1) / (in2 - in1);
    l3.b = out1 / in1 - l3.a * in1;
  }
  segments[segmentCount - 3].x = 0;
  segments[segmentCount - 3].y = segments[segmentCount - 2].y;
  return segments;
}

/** Port of libavfilter af_compand.c with no delay: one mono channel, envelope in the linear domain. */
export function compand(
  input: Float32Array,
  sampleRate: number,
  { attack, decay, points, gain_db }: AudioConstants['compand'],
): Float32Array {
  const segments = compandSegments(points, gain_db);
  const inMinLin = Math.exp(segments[1].x);
  const outMinLin = Math.exp(segments[1].y);
  const coefficient = (seconds: number) =>
    seconds > 1 / sampleRate ? 1 - Math.exp(-1 / (sampleRate * seconds)) : 1;
  const attackCoefficient = coefficient(attack);
  const decayCoefficient = coefficient(decay);

  const gainFor = (volume: number) => {
    if (volume < inMinLin) return outMinLin;
    let inLog = Math.log(volume);
    let i = 1;
    while (i < segments.length && !(inLog <= segments[i].x)) i++;
    const segment = segments[i - 1];
    inLog -= segment.x;
    return Math.exp(segment.y + inLog * (segment.a * inLog + segment.b));
  };

  const out = new Float32Array(input.length);
  let volume = 1;
  for (let i = 0; i < input.length; i++) {
    const delta = Math.abs(input[i]) - volume;
    volume += delta * (delta > 0 ? attackCoefficient : decayCoefficient);
    out[i] = input[i] * gainFor(volume);
  }
  return out;
}

/** mulberry32: a small seeded generator yielding uniform values in [0, 1). */
function seededUniform(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Pink noise as libavfilter asrc_anoisesrc.c makes it: uniform white through a Kellet filter. */
export function pinkNoise(length: number, amplitude: number, seed: number): Float32Array {
  const uniform = seededUniform(seed);
  const buf = new Float64Array(7);
  const out = new Float32Array(length);
  for (let i = 0; i < length; i++) {
    const white = amplitude * (2 * uniform() - 1);
    buf[0] = 0.99886 * buf[0] + white * 0.0555179;
    buf[1] = 0.99332 * buf[1] + white * 0.0750759;
    buf[2] = 0.969 * buf[2] + white * 0.153852;
    buf[3] = 0.8665 * buf[3] + white * 0.3104856;
    buf[4] = 0.55 * buf[4] + white * 0.5329522;
    buf[5] = -0.7616 * buf[5] - white * 0.016898;
    const pink = buf[0] + buf[1] + buf[2] + buf[3] + buf[4] + buf[5] + buf[6] + white * 0.5362;
    buf[6] = white * 0.115926;
    out[i] = pink * 0.11;
  }
  return out;
}

/**
 * The CLI's vintage chain on mono audio at `sampleRate`: the voice through high-pass, low-pass and
 * compand, plus pink hiss through its own band-limit, summed (amix normalize=0) over the voice length.
 */
export function vintageChain(
  mono: Float32Array,
  sampleRate: number,
  seed: number,
  constants: AudioConstants = engine.audio,
): Float32Array {
  const voice = compand(
    biquad(
      biquad(mono, 'highpass', constants.highpass_hz, sampleRate),
      'lowpass',
      constants.lowpass_hz,
      sampleRate,
    ),
    sampleRate,
    constants.compand,
  );
  const { amplitude, highpass_hz, lowpass_hz } = constants.hiss;
  const hiss = biquad(
    biquad(pinkNoise(mono.length, amplitude, seed), 'highpass', highpass_hz, sampleRate),
    'lowpass',
    lowpass_hz,
    sampleRate,
  );
  for (let i = 0; i < voice.length; i++) voice[i] += hiss[i];
  return voice;
}
