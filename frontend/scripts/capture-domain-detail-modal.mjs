import { spawn } from 'node:child_process';
import { mkdir } from 'node:fs/promises';
import path from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { chromium } from 'playwright';

const DEV_SERVER_URL = 'http://127.0.0.1:5173';
const SNAPSHOT_DIR = path.join('frontend', 'e2e', 'domain-detail.spec.ts-snapshots');

async function waitForServer(url, timeout = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    try {
      const response = await fetch(url, { method: 'GET' });
      if (response.ok) {
        return;
      }
    } catch (err) {
      // ignore until server starts
    }
    await delay(500);
  }
  throw new Error(`Timed out waiting for ${url}`);
}

function startDevServer() {
  const server = spawn('npm', ['run', 'dev', '--', '--host', '127.0.0.1', '--port', '5173'], {
    cwd: path.resolve('frontend'),
    env: { ...process.env, VITE_E2E_FIXTURES: 'true' },
    stdio: ['ignore', 'inherit', 'inherit'],
    shell: true
  });
  return server;
}

async function captureModalScreenshots() {
  await mkdir(SNAPSHOT_DIR, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage();

  await page.goto(`${DEV_SERVER_URL}/login`);
  await page.fill('input[name="username"]', 'admin');
  await page.fill('input[name="password"]', 'change_me');
  await page.click('button[type="submit"]');
  await page.waitForURL(`${DEV_SERVER_URL}/`);

  await page.goto(`${DEV_SERVER_URL}/domains`);
  await page.waitForSelector('tbody tr');
  await page.locator('tbody tr button').first().click();
  const modal = page.getByTestId('domain-detail-modal');
  await modal.waitFor({ state: 'visible' });
  await modal.screenshot({ path: path.join(SNAPSHOT_DIR, 'domain-detail-modal-light-chromium-win32.png') });
  await modal.getByRole('button', { name: 'Close domain detail dialog' }).click();

  await page.evaluate(() => document.documentElement.classList.add('dark'));
  await page.locator('tbody tr button').first().click();
  const modalDark = page.getByTestId('domain-detail-modal');
  await modalDark.waitFor({ state: 'visible' });
  await modalDark.screenshot({ path: path.join(SNAPSHOT_DIR, 'domain-detail-modal-dark-chromium-win32.png') });

  await modalDark.getByRole('button', { name: 'Close domain detail dialog' }).click();
  await browser.close();
}

async function main() {
  const server = startDevServer();
  try {
    await waitForServer(DEV_SERVER_URL);
    await captureModalScreenshots();
  } finally {
    server.kill();
  }
}

main().catch(error => {
  console.error(error);
  process.exit(1);
});
