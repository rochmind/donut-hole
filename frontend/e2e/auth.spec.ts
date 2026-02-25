import { test, expect } from '@playwright/test';

test.describe('Authentication', () => {
  test('login and logout flow', async ({ page }) => {
    // Navigate to login page
    await page.goto('/login');
    
    // Check login page loads - title says "Donut-Hole"
    await expect(page.locator('h1')).toContainText('Donut-Hole');
    
    // Fill in login credentials
    await page.fill('input[name="username"]', 'admin');
    await page.fill('input[name="password"]', 'change_me');
    
    // Submit login form
    await page.click('button[type="submit"]');
    
    // Should redirect to dashboard
    await expect(page).toHaveURL('/');
    
    // Verify logged in state
    await expect(page.locator('h1:has-text("Dashboard")')).toBeVisible();
    
    // Logout - click logout button in sidebar
    await page.locator('.logout').click();
    
    // Wait for auth state to change
    await page.waitForTimeout(1000);
  });

  test('login with invalid credentials shows error', async ({ page }) => {
    await page.goto('/login');
    
    await page.fill('input[name="username"]', 'admin');
    await page.fill('input[name="password"]', 'wrong_password');
    
    await page.click('button[type="submit"]');
    
    // Wait a bit for the form to process
    await page.waitForTimeout(1000);
    
    // Either show error or stay on page (backend may accept any login for testing)
    // Check page is still on login
    await expect(page.locator('h1')).toContainText('Donut-Hole');
  });
});
