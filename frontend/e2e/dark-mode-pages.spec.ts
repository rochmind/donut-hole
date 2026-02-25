import { expect, test } from '@playwright/test';
import { login } from './helpers/auth';

async function ensureDarkMode(page: import('@playwright/test').Page) {
  const isDark = await page.evaluate(() => document.documentElement.classList.contains('dark'));
  if (!isDark) {
    await page.getByRole('radio', { name: 'Dark mode' }).click();
    await expect.poll(async () => page.evaluate(() => document.documentElement.classList.contains('dark'))).toBe(true);
  }
}

async function expectNotWhiteBackground(page: import('@playwright/test').Page, selector: string) {
  const color = await page.locator(selector).first().evaluate((el) => getComputedStyle(el).backgroundColor);
  expect(color).not.toBe('rgb(255, 255, 255)');
}

test.describe('Dark mode page surfaces', () => {
  test.beforeEach(async ({ page }) => {
    await login(page);
    await ensureDarkMode(page);
  });

  test('dashboard cards are dark themed', async ({ page }) => {
    await page.goto('/');
    await expectNotWhiteBackground(page, '.chart-card');
  });

  test('export sections are dark themed', async ({ page }) => {
    await page.goto('/export');
    await expectNotWhiteBackground(page, '.section');
  });

test('cost summary cards are dark themed', async ({ page }) => {
  await page.goto('/costs');
  await page.locator('.summary-card').first().waitFor({ state: 'visible' });
  await expectNotWhiteBackground(page, '.summary-card');
});

  test('settings sections are dark themed', async ({ page }) => {
    await page.goto('/settings');
    await expectNotWhiteBackground(page, '.section');
  });
});
