import { expect, type Page } from '@playwright/test';

export async function login(page: Page) {
  await page.route('**/api/v1/auth/login', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        access_token: 'playwright-test-token',
        token_type: 'bearer',
      }),
    });
  });

  await page.goto('/login');

  await expect(async () => {
    await page.fill('input[name="username"]', 'admin');
    await page.fill('input[name="password"]', 'change_me');
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL('/', { timeout: 5000 });
    await expect(page.locator('nav.sidebar')).toBeVisible({ timeout: 5000 });
  }).toPass({
    timeout: 30000,
    intervals: [500, 1000, 2000, 5000],
  });
}
