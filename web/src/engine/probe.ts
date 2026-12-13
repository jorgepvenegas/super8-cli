import { ALL_FORMATS, BlobSource, Input } from 'mediabunny';
import type { SourceGeometry } from './framing';

export interface ClipInfo {
  geometry: SourceGeometry;
  fps: number;
  /** Seconds from the first frame to the end of the video track. */
  duration: number;
  hasAudio: boolean;
}

/** Reads what the studio shows about a clip; rejects with a readable message for unusable files. */
export async function probeClip(file: File): Promise<ClipInfo> {
  const input = new Input({ source: new BlobSource(file), formats: ALL_FORMATS });
  try {
    const track = await input.getPrimaryVideoTrack();
    if (!track) throw new Error('The file has no video track.');
    if (!(await track.canDecode())) {
      throw new Error('This browser cannot decode the video in this file.');
    }
    const firstTimestamp = await track.getFirstTimestamp();
    const stats = await track.computePacketStats(120);
    return {
      geometry: {
        width: await track.getDisplayWidth(),
        height: await track.getDisplayHeight(),
        rotation: await track.getRotation(),
        flip: await track.getFlip(),
      },
      fps: stats.averagePacketRate,
      duration: (await track.computeDuration()) - firstTimestamp,
      hasAudio: (await input.getPrimaryAudioTrack()) !== null,
    };
  } catch (error) {
    throw error instanceof Error && error.message
      ? error
      : new Error('This file could not be read as a video.');
  } finally {
    input.dispose();
  }
}
