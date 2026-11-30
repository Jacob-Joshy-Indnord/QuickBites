/**
 * This configuration defines how Playwright runs the preview acceptance tests.
 * It uses desktop Chromium as the browser engine; individual scenarios can
 * override the viewport dimensions. The web server entry starts the production
 * Next.js server on a dedicated loopback port so browser tests use pre-rendered
 * output rather than a hot reloading development server. The use settings share
 * that server address with the tests and retain traces when a scenario fails.
 * There are no custom functions in this module. The exported configuration keeps
 * execution consistent between local review and automation without relying on an
 * existing server or any remote environment.
 */
import { defineConfig, devices } from '@playwright/test';

const baseURL = 'http://127.0.0.1:3310';

export default defineConfig({
  testDir: './tests',
  use: { ...devices['Desktop Chrome'], baseURL, trace: 'retain-on-failure' },
  webServer: {
    command: 'npm run start -- --hostname 127.0.0.1 --port 3310',
    url: `${baseURL}/preview`,
  },
});
