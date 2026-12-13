import { expect, test } from '@playwright/test';
import { loadClip, removeSavePicker } from './probe';

test('the whole studio flow makes only same-origin requests and declares a self-only connect-src', async ({
  page,
  baseURL,
}) => {
  const origin = new URL(baseURL!).origin;
  const urls: string[] = [];
  page.on('request', (request) => urls.push(request.url()));

  await removeSavePicker(page);
  await loadClip(page, 'gray.mp4');
  await page.fill('#timestamp-slider', '1');
  await page.locator('.stock-card[data-stock="plusx"]').click();

  await page.click('#tab-clip');
  await page.fill('#preview-duration', '0.5');
  await page.click('#render-preview-btn');
  await expect(page.locator('#download-preview')).toBeVisible({ timeout: 90_000 });

  await page.click('#render-full-btn');
  await expect(page.locator('#download-mp4-btn')).toBeVisible({ timeout: 90_000 });

  expect(urls.length).toBeGreaterThan(0);
  for (const url of urls) {
    expect(url.startsWith(origin) || url.startsWith('blob:') || url.startsWith('data:'), url).toBe(
      true,
    );
  }
  const csp = await page
    .locator('meta[http-equiv="Content-Security-Policy"]')
    .getAttribute('content');
  expect(csp).toContain("connect-src 'self'");
});
