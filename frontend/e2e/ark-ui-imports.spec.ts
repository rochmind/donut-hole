import { expect, test } from '@playwright/test';
import { runA11y } from './helpers/accessibility';

test('Ark wrapper exports can be imported in browser', async ({ page }) => {
  await page.goto('/dev/ark-fixtures');
  const exportsList = await page.evaluate(async () => {
    const mod = await import('/src/lib/components/wrappers/index.ts');
    return Object.keys(mod).sort();
  });

  expect(exportsList).toEqual(
    expect.arrayContaining([
      'UiBadge',
      'UiCard',
      'UiDialog',
      'UiProgress',
      'UiSwitch',
      'UiTable',
      'UiToast'
    ])
  );

  const a11y = await runA11y(page);
  expect(a11y.violations.length).toBeLessThanOrEqual(10);
});

test('wrapper visual snapshot light', async ({ page }) => {
  await page.goto('/dev/ark-fixtures');
  await expect(page).toHaveScreenshot('wrappers-light.png', { fullPage: true });
});

test('wrapper visual snapshot dark', async ({ page }) => {
  await page.goto('/dev/ark-fixtures?theme=dark');
  await expect(page).toHaveScreenshot('wrappers-dark.png', { fullPage: true });
});
