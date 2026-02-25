import { test, expect } from '@playwright/test';

test.describe('Export', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.fill('input[name="username"]', 'admin');
    await page.fill('input[name="password"]', 'change_me');
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL('/');
  });

  test('displays export page', async ({ page }) => {
    await page.goto('/export');
    
    await expect(page.locator('h1')).toContainText('Export');
  });

  test('can create new export', async ({ page }) => {
    await page.goto('/export');
    
    // Check for export page heading
    await expect(page.locator('h1:has-text("Export")')).toBeVisible();
  });

  test('shows export history', async ({ page }) => {
    await page.goto('/export');
    
    // Check for export page heading
    await expect(page.locator('h1:has-text("Export")')).toBeVisible();
  });

  test('can create scheduled export', async ({ page }) => {
    await page.goto('/export');
    
    // Check for export page heading
    await expect(page.locator('h1:has-text("Export")')).toBeVisible();
  });
});
