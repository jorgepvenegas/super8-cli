import { expect, test } from '@playwright/test';
import { fixturePath, frameMeanRgb, probeVideo } from './probe';

test('renders a Kodachrome MP4 with the expected container and a warm cast', async ({ page }) => {
  await page.goto('/');
  await page.setInputFiles('#file', fixturePath('gray.mp4'));
  await page.selectOption('#stock', 'kodachrome');

  const started = Date.now();
  await page.click('#render');
  await expect(page.locator('#download')).toBeVisible({ timeout: 90_000 });
  const seconds = (Date.now() - started) / 1000;

  const [download] = await Promise.all([page.waitForEvent('download'), page.click('#download')]);
  const outPath = fixturePath('kodachrome-out.mp4');
  await download.saveAs(outPath);

  const probe = probeVideo(outPath);
  expect(probe.codec).toBe('h264');
  expect([probe.width, probe.height]).toEqual([960, 720]);
  expect(probe.frameRate).toBe('18/1');
  expect(Math.abs(probe.duration - 2.0)).toBeLessThanOrEqual(0.15);

  const [r, , b] = frameMeanRgb(outPath, 1);
  expect(r).toBeGreaterThan(b);

  console.log(
    `render throughput: ${(36 / seconds).toFixed(1)} fps (36 frames in ${seconds.toFixed(2)} s)`,
  );
});
