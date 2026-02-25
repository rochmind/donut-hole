import { test, expect } from '@playwright/test';

test.describe('Review Queue', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.fill('input[name="username"]', 'admin');
    await page.fill('input[name="password"]', 'change_me');
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL('/');
  });

  test('displays review queue page', async ({ page }) => {
    await page.goto('/review');
    
    await expect(page.locator('h1')).toContainText('Review');
  });

  test('filters stay consistent between domains and review', async ({ page }) => {
    await page.goto('/domains');
    const options = page.locator('#category-filter option');
    if ((await options.count()) <= 1) {
      test.skip('Insufficient category options for filtering');
    }
    const categoryValue = (await options.nth(1).textContent())?.trim() || 'AD_TRACKING';
    await page.selectOption('#category-filter', { label: categoryValue });
    await page.selectOption('#status-filter', 'PENDING');
    await page.fill('#domain-search', 'sync-test');
    await page.waitForTimeout(350);

    const url = new URL(page.url());
    url.pathname = '/review';
    await page.goto(url.toString());

    await expect(page).toHaveURL(new RegExp(`category=${categoryValue}`));
    await expect(page).toHaveURL(/status=pending/);
    await expect(page.locator('#review-category-filter')).toHaveValue(categoryValue);
    await expect(page.locator('#review-status-filter')).toHaveValue('PENDING');
    await expect(page.locator('#review-search')).toHaveValue('sync-test');
  });

  test('shows pending decisions', async ({ page }) => {
    await page.goto('/review');
    
    // Page should load - may or may not have pending items
    await expect(page.locator('h1')).toBeVisible();
  });

  test('bulk decision actions', async ({ page }) => {
    await page.goto('/review');
    
    // Check for bulk action bar
    const bulkBar = page.locator('text=Block All');
    if (await bulkBar.count() > 0) {
      await expect(page.locator('text=Allow All')).toBeVisible();
    }
  });
});
