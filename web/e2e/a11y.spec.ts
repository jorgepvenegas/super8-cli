import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { loadClip, removeSavePicker } from './probe';

const WCAG_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

async function checkAxe(page: import('@playwright/test').Page): Promise<void> {
  const results = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
  expect(results.violations).toEqual([]);
}

test.describe('automatic accessibility checks', () => {
  test('the start screen has no axe violations', async ({ page }) => {
    await page.goto('/');
    await page.locator('.stock-card').first().waitFor({ state: 'attached' });
    await checkAxe(page);
  });

  test('the loaded studio has no axe violations', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    await checkAxe(page);
  });

  test('the preview clip tab has no axe violations', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    await page.click('#tab-clip');
    await checkAxe(page);
  });
});

test.describe('keyboard and screen reader semantics', () => {
  test('the first tab stop is the visible file chooser, not the hidden input', async ({ page }) => {
    await page.goto('/');
    await page.locator('.stock-card').first().waitFor({ state: 'attached' });
    await page.keyboard.press('Tab');
    await expect(page.locator('#choose-file-btn')).toBeFocused();
    await expect(page.locator('#file-input')).toHaveAttribute('tabindex', '-1');
    await expect(page.locator('#upload-dropzone')).not.toHaveAttribute('role', 'button');
  });

  test('the preview tabs use arrow keys and roving tabindex', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    const still = page.locator('#tab-still');
    const clip = page.locator('#tab-clip');
    await expect(still).toBeFocused();
    await expect(still).toHaveAttribute('tabindex', '0');
    await expect(clip).toHaveAttribute('tabindex', '-1');

    await page.keyboard.press('ArrowRight');
    await expect(clip).toBeFocused();
    await expect(clip).toHaveAttribute('aria-selected', 'true');
    await expect(still).toHaveAttribute('tabindex', '-1');
    await expect(page.locator('#panel-clip')).toBeVisible();

    await page.keyboard.press('Home');
    await expect(still).toBeFocused();
    await expect(page.locator('#panel-still')).toBeVisible();
  });

  test('the decade filter moves with arrow keys and keeps one tab stop', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    const all = page.locator('#decade-filter [data-decade="all"]');
    await expect(all).toHaveAttribute('aria-checked', 'true');
    await expect(page.locator('#decade-filter [tabindex="0"]')).toHaveCount(1);
    await all.focus();
    await page.keyboard.press('ArrowRight');
    const next = page.locator('#decade-filter [aria-checked="true"]');
    await expect(next).not.toHaveText('All');
    await expect(next).toBeFocused();
    await expect(page.locator('#decade-filter [tabindex="0"]')).toHaveCount(1);
    await page.keyboard.press('End');
    await expect(page.locator('#decade-filter [aria-checked="true"]')).toBeFocused();
  });

  test('stock cards move with arrow keys and keep one tab stop', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    const selected = page.locator('.stock-card[aria-checked="true"]');
    await expect(selected).toHaveAttribute('data-stock', 'kodachrome');
    await expect(page.locator('.stock-card[tabindex="0"]')).toHaveCount(1);
    const first = await selected.getAttribute('data-stock');
    await selected.focus();
    await page.keyboard.press('ArrowDown');
    const next = page.locator('.stock-card[aria-checked="true"]');
    await expect(next).not.toHaveAttribute('data-stock', first!);
    await expect(next).toBeFocused();
    await expect(page.locator('.stock-card[tabindex="0"]')).toHaveCount(1);
  });

  test('frame-rate presets expose a pressed state', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    const fps18 = page.locator('[data-fps-preset="18"]');
    const fps24 = page.locator('[data-fps-preset="24"]');
    await expect(fps18).toHaveAttribute('aria-pressed', 'true');
    await expect(fps24).toHaveAttribute('aria-pressed', 'false');
    await fps24.click();
    await expect(fps24).toHaveAttribute('aria-pressed', 'true');
    await expect(fps18).toHaveAttribute('aria-pressed', 'false');
    await page.fill('#fps-input', '18');
    await page.locator('#fps-input').blur();
    await expect(fps18).toHaveAttribute('aria-pressed', 'true');
  });

  test('sliders and the duration field expose readable values', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    const split = page.locator('#split-slider');
    await split.focus();
    await page.keyboard.press('ArrowRight');
    await expect(split).toHaveAttribute('aria-valuetext', '51%');

    const timestamp = page.locator('#timestamp-slider');
    await timestamp.focus();
    await page.keyboard.press('ArrowRight');
    await expect(timestamp).toHaveAttribute('aria-valuetext', /00:00\.05 of 00:02\.00/);

    await page.fill('#grain-slider', '0.5');
    await expect(page.locator('#grain-slider')).toHaveAttribute('aria-valuetext', '0.50');
    await page.fill('#wear-slider', '0.25');
    await expect(page.locator('#wear-slider')).toHaveAttribute('aria-valuetext', '0.25');

    await page.click('#tab-clip');
    await page.fill('#preview-duration', '2');
    await expect(page.locator('#preview-duration')).toHaveAttribute(
      'aria-valuetext',
      '2.0 seconds',
    );
  });

  test('loading, clearing and errors keep focus on a visible control', async ({ page }) => {
    await loadClip(page, 'gray.mp4');
    await expect(page.locator('#tab-still')).toBeFocused();
    await page.click('#clear-clip-btn');
    await expect(page.locator('#choose-file-btn')).toBeFocused();

    await page.setInputFiles('#file-input', {
      name: 'notes.mp4',
      mimeType: 'video/mp4',
      buffer: Buffer.from('this is not a video'),
    });
    await expect(page.locator('#error-banner')).toBeVisible();
    await expect(page.locator('#choose-file-btn')).toBeFocused();
    await page.click('#error-dismiss');
    await expect(page.locator('#choose-file-btn')).toBeFocused();
  });

  test('starting an export focuses Cancel and percents stay out of the live region', async ({
    page,
  }) => {
    await removeSavePicker(page);
    await loadClip(page, 'wide.mp4');
    await page.selectOption('#resolution-select', '1080p');
    await page.fill('#fps-input', '120');
    await page.locator('#fps-input').blur();
    await page.click('#render-full-btn');
    await expect(page.locator('#cancel-export-btn')).toBeFocused();
    await expect(page.locator('#render-status-text')).toHaveText('Rendering', { timeout: 30_000 });
    await expect(page.locator('#render-percent')).toHaveAttribute('aria-hidden', 'true');
    await page.click('#cancel-export-btn');
    await expect(page.locator('#render-full-btn')).toBeFocused();
    await expect(page.locator('#render-status-text')).toContainText('cancelled');
  });

  test('reduced motion turns off the spinner animation', async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.goto('/');
    const animation = await page
      .locator('.spinner')
      .evaluate((element) => getComputedStyle(element).animationName);
    expect(animation).toBe('none');
  });
});
