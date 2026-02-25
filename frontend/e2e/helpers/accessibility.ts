import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';

export async function runA11y(page: Page) {
  return new AxeBuilder({ page }).analyze();
}
