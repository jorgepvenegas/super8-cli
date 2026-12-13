import { expect, test } from '@playwright/test';
import { fixturePath } from './probe';

test('page makes only same-origin requests and declares a self-only connect-src', async ({
  page,
  baseURL,
}) => {
  const origin = new URL(baseURL!).origin;
  const urls: string[] = [];
  page.on('request', (request) => urls.push(request.url()));

  await page.goto('/');
  await page.setInputFiles('#file', fixturePath('gray.mp4'));
  await page.click('#render');
  await expect(page.locator('#download')).toBeVisible({ timeout: 90_000 });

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
