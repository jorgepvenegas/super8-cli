import { expect, test } from '@playwright/test';
import {
  audioRmsDb,
  fixturePath,
  highBandRatioDb,
  probeAudio,
  probeVideo,
  renderInBrowser,
  type UiOptions,
} from './probe';

// Short renders: this suite is about the audio track, not the look.
const fast: Partial<UiOptions> = { resolution: '480p' };

test('vintage gives one mono 44.1 kHz AAC stream as long as the video', async ({ page }) => {
  const out = await renderInBrowser(
    page,
    'av.mp4',
    { ...fast, audio: 'vintage' },
    'audio-vintage.mp4',
  );
  const streams = probeAudio(out);
  expect(streams).toHaveLength(1);
  expect(streams[0]).toMatchObject({ codec: 'aac', channels: 1, sampleRate: 44100 });
  expect(Math.abs(streams[0].duration - probeVideo(out).duration)).toBeLessThanOrEqual(0.1);
  await expect(page.locator('#audio-note')).toHaveText('');
});

test('vintage resamples a 48 kHz source to mono 44.1 kHz at the same level as the 44.1 kHz source', async ({
  page,
}) => {
  const at44 = await renderInBrowser(page, 'av.mp4', { ...fast, audio: 'vintage' }, 'audio-44.mp4');
  const at48 = await renderInBrowser(
    page,
    'av48.mp4',
    { ...fast, audio: 'vintage' },
    'audio-48.mp4',
  );
  expect(probeAudio(at48)).toMatchObject([{ codec: 'aac', channels: 1, sampleRate: 44100 }]);
  expect(Math.abs(audioRmsDb(at48) - audioRmsDb(at44))).toBeLessThanOrEqual(0.5);
});

test('keep gives an AAC stream with the source channel count', async ({ page }) => {
  const out = await renderInBrowser(page, 'av.mp4', { ...fast, audio: 'keep' }, 'audio-keep.mp4');
  const streams = probeAudio(out);
  expect(streams).toHaveLength(1);
  expect(streams[0]).toMatchObject({ codec: 'aac', channels: 2 });
  expect(Math.abs(streams[0].duration - probeVideo(out).duration)).toBeLessThanOrEqual(0.1);
});

test('silent gives no audio stream', async ({ page }) => {
  const out = await renderInBrowser(
    page,
    'av.mp4',
    { ...fast, audio: 'silent' },
    'audio-silent.mp4',
  );
  expect(probeAudio(out)).toHaveLength(0);
});

for (const audio of ['vintage', 'keep']) {
  test(`a source with no audio track gives no audio stream in ${audio} mode`, async ({ page }) => {
    const out = await renderInBrowser(
      page,
      'chart.mp4',
      { ...fast, audio, previewSeconds: 0.5 },
      `audio-none-${audio}.mp4`,
    );
    expect(probeAudio(out)).toHaveLength(0);
    await expect(page.locator('#preview-clip-meta')).toContainText(
      'The source has no audio track.',
    );
  });
}

for (const audio of ['vintage', 'keep']) {
  test(`preview start 0.5 length 1.0 gives 1 s of ${audio} audio`, async ({ page }) => {
    const out = await renderInBrowser(
      page,
      'av.mp4',
      { ...fast, audio, previewStart: 0.5, previewSeconds: 1 },
      `audio-window-${audio}.mp4`,
    );
    const streams = probeAudio(out);
    expect(streams).toHaveLength(1);
    expect(Math.abs(streams[0].duration - 1)).toBeLessThanOrEqual(0.1);
  });
}

test('vintage matches the CLI in level and in high-band energy', async ({ page }) => {
  const out = await renderInBrowser(
    page,
    'av.mp4',
    { ...fast, audio: 'vintage' },
    'audio-parity.mp4',
  );
  const cli = fixturePath('av-cli-vintage.mp4');
  const source = fixturePath('av.mp4');
  const numbers = (path: string) => ({
    rmsDb: audioRmsDb(path),
    midBandDb: audioRmsDb(path, 'highpass=f=300,lowpass=f=3000'),
    highBandDb: audioRmsDb(path, 'highpass=f=8000,highpass=f=8000'),
    highOverMidDb: highBandRatioDb(path),
  });
  const measured = { source: numbers(source), cli: numbers(cli), browser: numbers(out) };
  console.log(`audio parity (dB): ${JSON.stringify(measured, null, 2)}`);

  expect(Math.abs(measured.browser.rmsDb - measured.cli.rmsDb)).toBeLessThanOrEqual(1.5);
  expect(Math.abs(measured.browser.highOverMidDb - measured.cli.highOverMidDb)).toBeLessThanOrEqual(
    3,
  );
});
