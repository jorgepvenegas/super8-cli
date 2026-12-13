import type { ClipInfo } from '../engine/probe';
import type { Preview } from '../engine/preview';
import { defaultStock } from '../engine/presets';
import { defaultRenderOptions, type RenderOptions } from '../engine/render';

export interface LoadedClip {
  file: File;
  info: ClipInfo;
  preview: Preview;
}

export const state = {
  clip: null as LoadedClip | null,
  options: defaultRenderOptions(defaultStock) as RenderOptions,
  /** Position of the still frames, in seconds from the start of the clip. */
  timestamp: 0,
  /** Required browser features that are missing; export and preview clips are off when set. */
  missing: [] as string[],
  /** A preview clip or an export is rendering. */
  busy: false,
};

export type Topic = 'clip' | 'options' | 'timestamp' | 'busy';

const bus = new EventTarget();
export const emit = (topic: Topic) => bus.dispatchEvent(new Event(topic));
export const on = (topic: Topic, listener: () => void) => bus.addEventListener(topic, listener);

export const canRender = () => state.clip !== null && !state.busy && state.missing.length === 0;
