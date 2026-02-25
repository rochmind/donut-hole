import { test, expect } from '@playwright/test';

test.describe('Navigation', () => {
  test('sidebar navigation works correctly', async ({ page }) => {
    // Login first
    await page.goto('/login');
    await page.fill('input[name="username"]', 'admin');
    await page.fill('input[name="password"]', 'change_me');
    await page.click('button[type="submit"]');
    
    // Wait for dashboard to load
    await expect(page).toHaveURL('/');
    await expect(page.locator('h1:has-text("Dashboard")')).toBeVisible();
    
    console.log('On Dashboard, URL:', page.url());
    
    // Navigate to Domains
    await page.click('button:has-text("Domains")');
    await page.waitForTimeout(2000); // Wait for navigation
    console.log('After clicking Domains, URL:', page.url());
    await expect(page.locator('h1:has-text("Domains")')).toBeVisible({ timeout: 10000 });
    
    // Navigate to Review
    await page.click('button:has-text("Review")');
    await page.waitForTimeout(2000); // Wait for navigation
    console.log('After clicking Review, URL:', page.url());
    await expect(page.locator('h1:has-text("Review")')).toBeVisible({ timeout: 10000 });
    
    // Navigate to Export
    await page.click('button:has-text("Export")');
    await page.waitForTimeout(2000); // Wait for navigation
    console.log('After clicking Export, URL:', page.url());
    await expect(page.locator('h1:has-text("Export")')).toBeVisible({ timeout: 10000 });
    
    // Navigate to Settings
    await page.click('button:has-text("Settings")');
    await page.waitForTimeout(2000); // Wait for navigation
    console.log('After clicking Settings, URL:', page.url());
    await expect(page.locator('h1:has-text("Settings")')).toBeVisible({ timeout: 10000 });
    
    // Navigate back to Dashboard
    await page.click('button:has-text("Dashboard")');
    await page.waitForTimeout(2000); // Wait for navigation
    console.log('After clicking Dashboard, URL:', page.url());
    await expect(page.locator('h1:has-text("Dashboard")')).toBeVisible({ timeout: 10000 });
  });
});
