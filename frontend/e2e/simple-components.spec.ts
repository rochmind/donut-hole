import { expect, test } from '@playwright/test';
import { runA11y } from './helpers/accessibility';
import { login } from './helpers/auth';

test.beforeEach(async ({ page }) => {
  await login(page);
});

test('CategoryBadge renders with ARIA and dark mode', async ({ page }) => {
  await page.goto('/dev/simple-component-fixtures?theme=dark');
  const badge = page.locator('[aria-label="Category MALWARE"]');
  await expect(badge).toBeVisible();
  await expect(page.locator('main.fixtures')).toHaveClass(/dark/);
});

test('StatsCard renders and exposes ARIA label', async ({ page }) => {
  await page.goto('/dev/simple-component-fixtures');
  await expect(page.locator('[aria-label="Stat Total Domains"]')).toBeVisible();
  const trendCard = page.getByTestId('statscard-trend-sample');
  await expect(trendCard).toBeVisible();
  const trendElement = trendCard.locator('[data-trend-direction="up"]');
  await expect(trendElement).toHaveClass(/trend-up/);
  await expect(trendElement.locator('.trend-value')).toHaveText('12%');
});

test('Toast renders and auto-hides', async ({ page }) => {
  await page.goto('/dev/simple-component-fixtures');
  await page.getByRole('button', { name: 'Show Toast' }).click();
  await expect(page.getByText('Fixture toast message')).toBeVisible();
  const toastRoot = page.locator("[data-scope='toast'][data-state='open']").first();
  await expect(toastRoot).toBeVisible();
  const transition = await toastRoot.evaluate(el => getComputedStyle(el).transitionDuration);
  expect(transition).toContain('0.2s');
  await expect(page.getByText('Fixture toast message')).toBeHidden({ timeout: 5000 });
});

test('dashboard stats cards show trend indicators', async ({ page }) => {
  await page.route('**/api/v1/stats', route =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        total_domains: 100,
        pending_review: 10,
        pending_analysis: 5,
        by_category: { Malware: 4 },
        by_decision: { block: 10, approve: 5 },
        top_devices: [],
        trends: {
          total_domains: { direction: 'up', percent: 12 },
          pending_review: { direction: 'down', percent: 5 },
          block: { direction: 'up', percent: 8 },
          approve: { direction: 'neutral', percent: 0 }
        }
      })
    })
  );
  await page.goto('/');
  const totalCard = page.getByTestId('statscard-total-domains');
  await expect(totalCard.locator('.trend')).toHaveClass(/trend-up/);
  await expect(totalCard.locator('.trend-value')).toHaveText('12%');
});

test('ThemeToggle toggles and persists globally', async ({ page }) => {
  await page.goto('/dev/simple-component-fixtures');
  await page
    .getByRole('region', { name: 'Theme toggle fixture' })
    .getByRole('radio', { name: 'Dark mode' })
    .click();
  await expect(page.locator('html')).toHaveClass(/dark/);

  const savedTheme = await page.evaluate(() => localStorage.getItem('theme-mode'));
  expect(savedTheme).toBe('dark');
});

test('ConfidenceIndicator renders with ARIA and dark mode', async ({ page }) => {
  await page.goto('/dev/simple-component-fixtures?theme=dark');
  await expect(page.locator('[aria-label="Confidence indicator"]')).toBeVisible();
  await expect(page.locator('[aria-label="Confidence 84 percent High"]')).toBeVisible();
});

test('Simple component visual snapshots light and dark', async ({ page }) => {
  await page.goto('/dev/simple-component-fixtures');
  await expect(page).toHaveScreenshot('simple-components-light.png');

  await page.goto('/dev/simple-component-fixtures?theme=dark');
  await expect(page).toHaveScreenshot('simple-components-dark.png');
});

test('Simple component axe audit', async ({ page }) => {
  await page.goto('/dev/simple-component-fixtures');
  const audit = await runA11y(page);
  expect(audit.violations.length).toBeLessThanOrEqual(5);
});
