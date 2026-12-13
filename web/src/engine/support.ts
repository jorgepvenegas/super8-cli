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
