import { test, expect } from '@playwright/test';

const getToggle = (page: import('@playwright/test').Page, label: string) =>
  page.getByRole('radio', { name: `${label} mode` });

async function login(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.fill('input[name="username"]', 'admin');
  await page.fill('input[name="password"]', 'change_me');
  await page.click('button[type="submit"]');
  await expect(page).toHaveURL('/', { timeout: 10000 });
}

test.describe('Theme toggle', () => {
  test.beforeEach(async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'light' });
    await login(page);
    await page.evaluate(() => {
      localStorage.removeItem('theme-mode');
      document.documentElement.classList.remove('dark');
      document.documentElement.classList.remove('high-contrast');
    });
    await page.goto('/domains');
  });

  test('dark mode switch toggles document class', async ({ page }) => {
    const darkToggle = getToggle(page, 'Dark');
    await darkToggle.click();
    await page.waitForFunction(() => document.documentElement.classList.contains('dark'));
    const isDark = await page.evaluate(() => document.documentElement.classList.contains('dark'));
    expect(isDark).toBe(true);
    await expect(darkToggle).toHaveAttribute('aria-checked', 'true');

    const lightToggle = getToggle(page, 'Light');
    await lightToggle.click();
    await page.waitForFunction(() => !document.documentElement.classList.contains('dark'));
    const isLight = await page.evaluate(() => document.documentElement.classList.contains('dark'));
    expect(isLight).toBe(false);
    await expect(lightToggle).toHaveAttribute('aria-checked', 'true');
  });

  test('dark mode persists after reload', async ({ page }) => {
    const darkToggle = getToggle(page, 'Dark');
    await darkToggle.click();
    await page.waitForFunction(() => document.documentElement.classList.contains('dark'));
    await page.reload();
    await page.waitForFunction(() => document.documentElement.classList.contains('dark'));
    const persisted = await page.evaluate(() => localStorage.getItem('theme-mode'));
    expect(persisted).toBe('dark');
    const stillDark = await page.evaluate(() => document.documentElement.classList.contains('dark'));
    expect(stillDark).toBe(true);
  });

  test('system preference follows OS color scheme', async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'dark' });
    await page.goto('/domains');
    const systemToggle = getToggle(page, 'System');
    await expect(systemToggle).toHaveAttribute('aria-checked', 'true');
    const isSystemDark = await page.evaluate(() => document.documentElement.classList.contains('dark'));
    expect(isSystemDark).toBe(true);

    const lightToggle = getToggle(page, 'Light');
    await lightToggle.click();
    const isLightAfter = await page.evaluate(() => document.documentElement.classList.contains('dark'));
    expect(isLightAfter).toBe(false);
    await systemToggle.click();
    const isDarkAgain = await page.evaluate(() => document.documentElement.classList.contains('dark'));
    expect(isDarkAgain).toBe(true);
  });

  test('high contrast mode applies contrast class and persists', async ({ page }) => {
    const highContrastToggle = getToggle(page, 'High contrast');
    await highContrastToggle.click();
    await expect(highContrastToggle).toHaveAttribute('aria-checked', 'true');
    await page.waitForFunction(() => document.documentElement.classList.contains('high-contrast'));
    await page.reload();
    await page.waitForFunction(() => document.documentElement.classList.contains('high-contrast'));
    const stillHigh = await page.evaluate(() => document.documentElement.classList.contains('high-contrast'));
    expect(stillHigh).toBe(true);
    const persisted = await page.evaluate(() => localStorage.getItem('theme-mode'));
    expect(persisted).toBe('high-contrast');
  });
});
