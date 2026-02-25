import { test, expect } from '@playwright/test';
import { runA11y } from './helpers/accessibility';

async function login(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.fill('input[name="username"]', 'admin');
  await page.fill('input[name="password"]', 'change_me');
  await page.click('button[type="submit"]');
  await expect(page).toHaveURL('/', { timeout: 10000 });
}

test.describe('Accessibility audits', () => {
  test.beforeEach(async ({ page }) => {
    await login(page);
  });

  test('run axe on domains and review pages', async ({ page }) => {
    await page.goto('/domains');
    const domainsAudit = await runA11y(page);
    expect(domainsAudit.violations.length).toBeLessThanOrEqual(5);

    await page.goto('/review');
    const reviewAudit = await runA11y(page);
    expect(reviewAudit.violations.length).toBeLessThanOrEqual(5);
  });

  test('dark mode audit keeps contrast healthy', async ({ page }) => {
    await page.goto('/domains');
    await page.evaluate(() => {
      localStorage.removeItem('theme-mode');
      document.documentElement.classList.remove('dark');
      document.documentElement.classList.remove('high-contrast');
    });
    const toggle = page.getByRole('radio', { name: 'Dark mode' });
    await toggle.click();
    await page.waitForFunction(() => document.documentElement.classList.contains('dark'));

    const darkAudit = await runA11y(page);
    expect(darkAudit.violations.length).toBeLessThanOrEqual(5);
  });

  test('keyboard-first navigation aligns with WCAG focus order', async ({ page }) => {
    await page.goto('/domains');
    const skipLink = page.getByRole('link', { name: 'Skip to main content' });
    let focusedSkip = false;
    for (let i = 0; i < 5; i += 1) {
      await page.keyboard.press('Tab');
      if (await skipLink.evaluate((node) => node === document.activeElement)) {
        focusedSkip = true;
        break;
      }
    }
    expect(focusedSkip).toBe(true);
    await page.keyboard.press('Enter');
    await expect(page.locator('main#main-content')).toBeFocused();
    await page.keyboard.press('Tab');
    const focusInsideMain = await page.evaluate(() => {
      const active = document.activeElement;
      return Boolean(active && active.closest('main#main-content'));
    });
    expect(focusInsideMain).toBe(true);
    const audit = await runA11y(page);
    expect(audit.violations.length).toBeLessThanOrEqual(5);
  });
});
