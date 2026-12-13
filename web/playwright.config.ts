import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  // Parity renders every stock through the CLI as well, so it only runs via `npm run parity`.
  testIgnore: process.env.PARITY ? [] : /parity\.spec\.ts/,
  globalSetup: './e2e/global-setup.ts',
  timeout: 120_000,
  workers: 1,
  use: {
    channel: 'chrome',
    baseURL: 'http://localhost:4173',
  },
  webServer: {
    command: 'npm run build && npm run preview',
    url: 'http://localhost:4173',
    reuseExistingServer: false,
  },
});
