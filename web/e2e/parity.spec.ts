import { execFileSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect, test } from '@playwright/test';
import { fixturePath, frameRgb, meanAbsDifference, renderInBrowser } from './probe';

// Parity of the browser look against the Python CLI on a synthetic colour chart. Run through
// `npm run parity`; the default `npx playwright test` skips it (see playwright.config.ts).

const TOLERANCE = 10; // per-channel mean absolute difference, in 0-255 code values (C3)
const FRAME_TIME = 0.5;
const REPO_ROOT = resolve('..');
const OUT = resolve('parity-out');
const stocks: string[] = JSON.parse(readFileSync('src/presets.json', 'utf8')).stocks.map(
  (s: { stock: string }) => s.stock,
);

function renderWithCli(stock: string, extra: string[], out: string): void {
  execFileSync(
    'uv',
    [
      'run',
      '--no-sync',
      'super8',
      fixturePath('chart.mp4'),
      '-p',
      stock,
      '--audio',
      'silent',
      '--resolution',
      '480p',
      '--preview-seconds',
      '1',
      '-o',
      out,
      '-y',
      ...extra,
    ],
    { cwd: REPO_ROOT, stdio: 'pipe' },
  );
}

function tile(video: string, png: string): void {
  execFileSync('ffmpeg', [
    '-v',
    'error',
    '-y',
    '-ss',
    String(FRAME_TIME),
    '-i',
    video,
    '-frames:v',
    '1',
    '-vf',
    'scale=320:240',
    png,
  ]);
}

const differences: Record<string, { grade: number[]; withBorder: number[] }> = {};

test.describe.configure({ mode: 'serial' });
test.beforeAll(() => mkdirSync(OUT, { recursive: true }));

for (const stock of stocks) {
  test(`${stock} matches the CLI`, async ({ page }) => {
    // Numeric guard: no grain, no wear (the CLI default), with and without the gate border.
    for (const border of [false, true]) {
      const suffix = border ? 'border' : 'grade';
      const cliOut = resolve(OUT, `${stock}-cli-${suffix}.mp4`);
      renderWithCli(stock, ['--grain', '0', ...(border ? [] : ['--no-border'])], cliOut);
      const browserOut = await renderInBrowser(
        page,
        'chart.mp4',
        { stock, resolution: '480p', grain: 0, border, previewSeconds: 1 },
        `${stock}-browser-${suffix}.mp4`,
      );
      const diff = meanAbsDifference(
        frameRgb(cliOut, FRAME_TIME),
        frameRgb(browserOut, FRAME_TIME),
      );
      differences[stock] ??= { grade: [], withBorder: [] };
      differences[stock][border ? 'withBorder' : 'grade'] = diff;
      console.log(`${stock} ${suffix}: ${diff.map((d) => d.toFixed(2)).join(' ')}`);
      for (const channel of diff)
        expect.soft(channel, `${stock} ${suffix}`).toBeLessThanOrEqual(TOLERANCE);
    }

    // Contact sheet row: the CLI defaults (grain and border on) side by side with the browser.
    const cliDefault = resolve(OUT, `${stock}-cli-default.mp4`);
    renderWithCli(stock, [], cliDefault);
    const browserDefault = await renderInBrowser(
      page,
      'chart.mp4',
      { stock, resolution: '480p', previewSeconds: 1 },
      `${stock}-browser-default.mp4`,
    );
    tile(fixturePath('chart.mp4'), resolve(OUT, `${stock}-source.png`));
    tile(cliDefault, resolve(OUT, `${stock}-cli.png`));
    tile(browserDefault, resolve(OUT, `${stock}-browser.png`));
  });
}

test('a display-rotated clip matches the CLI', async ({ page }) => {
  const cliOut = resolve(OUT, 'rotated-cli.mp4');
  execFileSync(
    'uv',
    [
      'run',
      '--no-sync',
      'super8',
      fixturePath('chart-rot90.mp4'),
      '-p',
      'kodachrome',
      '--audio',
      'silent',
    ]
      .concat([
        '--resolution',
        '480p',
        '--aspect',
        'original',
        '--preview-seconds',
        '1',
        '--grain',
        '0',
      ])
      .concat(['--no-border', '-o', cliOut, '-y']),
    { cwd: REPO_ROOT, stdio: 'pipe' },
  );
  const browserOut = await renderInBrowser(
    page,
    'chart-rot90.mp4',
    {
      stock: 'kodachrome',
      resolution: '480p',
      aspect: 'original',
      grain: 0,
      border: false,
      previewSeconds: 1,
    },
    'rotated-browser.mp4',
  );
  const diff = meanAbsDifference(frameRgb(cliOut, FRAME_TIME), frameRgb(browserOut, FRAME_TIME));
  console.log(`rotated source: ${diff.map((d) => d.toFixed(2)).join(' ')}`);
  for (const channel of diff) expect.soft(channel, 'rotated source').toBeLessThanOrEqual(TOLERANCE);
});

test('writes the contact sheet and difference report', () => {
  const rows = stocks.map((stock) => {
    const [a, b, c] = ['source', 'cli', 'browser'].map((kind) =>
      resolve(OUT, `${stock}-${kind}.png`),
    );
    return { stock, files: [a, b, c] };
  });
  const inputs = rows.flatMap((row) => row.files.flatMap((file) => ['-i', file]));
  const labelled = rows.map(
    (row, i) =>
      `[${i * 3}][${i * 3 + 1}][${i * 3 + 2}]hstack=inputs=3,` +
      `drawtext=text='${row.stock}':x=8:y=8:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6[r${i}]`,
  );
  const stacked = `${rows.map((_, i) => `[r${i}]`).join('')}vstack=inputs=${rows.length}`;
  execFileSync('ffmpeg', [
    '-v',
    'error',
    '-y',
    ...inputs,
    '-filter_complex',
    `${labelled.join(';')};${stacked}`,
    resolve(OUT, 'contact-sheet.png'),
  ]);
  writeFileSync(resolve(OUT, 'report.json'), JSON.stringify(differences, null, 2));

  const worst = Math.max(
    ...Object.values(differences).flatMap((d) => [...d.grade, ...d.withBorder]),
  );
  console.log(`max per-channel mean absolute difference: ${worst.toFixed(2)} / 255`);
  expect(worst).toBeLessThanOrEqual(TOLERANCE);
});
