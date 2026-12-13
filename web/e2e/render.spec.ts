import { readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';
import {
  fixturePath,
  frameMeanRgb,
  probeVideo,
  regionMeanRgb,
  regionMeansPerFrame,
  renderInBrowser,
  type UiOptions,
} from './probe';

const stocks: string[] = JSON.parse(readFileSync('src/presets.json', 'utf8')).stocks.map(
  (s: { stock: string }) => s.stock,
);

function expectContainer(
  path: string,
  expected: { width: number; height: number; fps: number; seconds: number },
): void {
  const probe = probeVideo(path);
  expect(probe.codec).toBe('h264');
  expect([probe.width, probe.height]).toEqual([expected.width, expected.height]);
  expect(probe.frameRate).toBe(`${expected.fps}/1`);
  expect(Math.abs(probe.duration - expected.seconds)).toBeLessThanOrEqual(0.15);
}

test('renders a Kodachrome MP4 at the CLI defaults with a warm cast', async ({ page }) => {
  const started = Date.now();
  const out = await renderInBrowser(page, 'gray.mp4', { stock: 'kodachrome' }, 'default-out.mp4');
  console.log(`default render: ${((Date.now() - started) / 1000).toFixed(2)} s for 36 frames`);

  expectContainer(out, { width: 960, height: 720, fps: 18, seconds: 2 });
  // The border matte is dark, so measure the gate interior only.
  const [r, , b] = regionMeanRgb(out, 1, [200, 200, 560, 520]);
  expect(r).toBeGreaterThan(b);
});

for (const stock of stocks) {
  test(`renders ${stock} to a valid MP4`, async ({ page }) => {
    const out = await renderInBrowser(
      page,
      'chart.mp4',
      { stock, resolution: '480p', previewSeconds: 0.5 },
      `stock-${stock}.mp4`,
    );
    expectContainer(out, { width: 640, height: 480, fps: 18, seconds: 0.5 });
  });
}

// Output sizes and timing for the option matrix; each row names the fixture it renders.
const MATRIX: [string, string, Partial<UiOptions>, [number, number, number, number]][] = [
  ['720p crop', 'chart.mp4', { resolution: '720p', previewSeconds: 0.5 }, [960, 720, 18, 0.5]],
  ['1080p crop', 'chart.mp4', { resolution: '1080p', previewSeconds: 0.5 }, [1440, 1080, 18, 0.5]],
  [
    'pillarbox on 16:9',
    'wide.mp4',
    { resolution: '480p', aspect: 'pillarbox', previewSeconds: 0.5 },
    [640, 480, 18, 0.5],
  ],
  [
    'original on 16:9',
    'wide.mp4',
    { resolution: '480p', aspect: 'original', previewSeconds: 0.5 },
    [854, 480, 18, 0.5],
  ],
  [
    'original on 9:16',
    'tall.mp4',
    { resolution: '480p', aspect: 'original', previewSeconds: 0.5 },
    [480, 854, 18, 0.5],
  ],
  ['24 fps', 'chart24.mp4', { resolution: '480p', fps: 24, previewSeconds: 1 }, [640, 480, 24, 1]],
  [
    'preview start 0.5 length 1.0',
    'chart.mp4',
    { resolution: '480p', previewStart: 0.5, previewSeconds: 1 },
    [640, 480, 18, 1],
  ],
];

for (const [name, fixture, options, [width, height, fps, seconds]] of MATRIX) {
  test(`matrix: ${name}`, async ({ page }) => {
    const out = await renderInBrowser(
      page,
      fixture,
      options,
      `matrix-${fixture}-${name}.mp4`.replaceAll(' ', '-'),
    );
    expectContainer(out, { width, height, fps, seconds });
  });
}

test('a clip flagged with a display rotation renders upright at its display size', async ({
  page,
}) => {
  const out = await renderInBrowser(
    page,
    'chart-rot90.mp4',
    { resolution: '480p', aspect: 'original', previewSeconds: 0.5 },
    'rotated.mp4',
  );
  expectContainer(out, { width: 480, height: 640, fps: 18, seconds: 0.5 });
});

test('preview start picks frames from that point of the clip', async ({ page }) => {
  // gray.mp4's black box is at x = 200 * t, so at t = 1 it covers x = 200 to 280.
  const options = { resolution: '480p', grain: 0, border: false, previewSeconds: 0.5 };
  const fromStart = await renderInBrowser(page, 'gray.mp4', options, 'start-0.mp4');
  const fromOneSecond = await renderInBrowser(
    page,
    'gray.mp4',
    { ...options, previewStart: 1 },
    'start-1.mp4',
  );
  const box: [number, number, number, number] = [215, 110, 50, 60];
  expect(regionMeansPerFrame(fromStart, box)[0]).toBeGreaterThan(90);
  expect(regionMeansPerFrame(fromOneSecond, box)[0]).toBeLessThan(40);
});

test('pillarbox leaves black bars above and below a 16:9 source', async ({ page }) => {
  const out = await renderInBrowser(
    page,
    'wide.mp4',
    { resolution: '480p', aspect: 'pillarbox', border: false, grain: 0, previewSeconds: 0.5 },
    'pillarbox.mp4',
  );
  // 16:9 inside 4:3 leaves a 60 px bar at the top; the picture itself is far brighter.
  const [bar] = regionMeanRgb(out, 0.2, [60, 4, 580, 40]);
  const [picture] = regionMeanRgb(out, 0.2, [60, 100, 580, 380]);
  expect(bar).toBeLessThan(12);
  expect(picture).toBeGreaterThan(40);
});

test('the film-gate border darkens the corners', async ({ page }) => {
  const options = { resolution: '480p', grain: 0, previewSeconds: 0.5 };
  const withBorder = await renderInBrowser(page, 'chart.mp4', options, 'border-on.mp4');
  const without = await renderInBrowser(
    page,
    'chart.mp4',
    { ...options, border: false },
    'border-off.mp4',
  );
  const corner: [number, number, number, number] = [0, 0, 12, 12];
  const [dark] = regionMeanRgb(withBorder, 0.2, corner);
  const [lit] = regionMeanRgb(without, 0.2, corner);
  expect(dark).toBeLessThan(20);
  expect(lit).toBeGreaterThan(dark + 40);
});

test('a start splice flash brightens the first frame and fades out', async ({ page }) => {
  const options = { resolution: '480p', grain: 0, previewSeconds: 1 };
  const plain = await renderInBrowser(page, 'chart.mp4', options, 'splice-none.mp4');
  const flash = await renderInBrowser(
    page,
    'chart.mp4',
    { ...options, spliceFlash: 'start' },
    'splice-start.mp4',
  );
  const [plainR, plainG] = frameMeanRgb(plain, 0);
  const [flashR, flashG] = frameMeanRgb(flash, 0);
  expect(flashR + flashG).toBeGreaterThan(plainR + plainG + 80);
  // Past the flash (0.28 s) the two renders are back to the same exposure.
  const [lateFlash] = frameMeanRgb(flash, 0.8);
  const [latePlain] = frameMeanRgb(plain, 0.8);
  expect(Math.abs(lateFlash - latePlain)).toBeLessThan(2);
});

test('wear draws scratches that a clean render does not have', async ({ page }) => {
  const options = { resolution: '480p', grain: 0, border: false, previewSeconds: 1 };
  const clean = await renderInBrowser(page, 'chart.mp4', options, 'wear-0.mp4');
  const worn = await renderInBrowser(page, 'chart.mp4', { ...options, wear: 1 }, 'wear-1.mp4');
  // The first scratch lane sits near x = 0.31 * width and flickers on for a tenth of a second.
  const band: [number, number, number, number] = [194, 0, 12, 480];
  const cleanMeans = regionMeansPerFrame(clean, band);
  const wornMeans = regionMeansPerFrame(worn, band);
  const largest = Math.max(...wornMeans.map((mean, i) => Math.abs(mean - cleanMeans[i])));
  expect(largest).toBeGreaterThan(1.5);
});

test('render throughput at each output size', async ({ page }) => {
  for (const resolution of ['480p', '720p', '1080p']) {
    const started = Date.now();
    await renderInBrowser(page, 'wide.mp4', { resolution }, `throughput-${resolution}.mp4`);
    const seconds = (Date.now() - started) / 1000;
    console.log(
      `throughput ${resolution}: ${(36 / seconds).toFixed(1)} fps (36 frames in ${seconds.toFixed(2)} s, page load included)`,
    );
  }
});
