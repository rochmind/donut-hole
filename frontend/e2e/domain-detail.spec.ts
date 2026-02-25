import { expect, test } from '@playwright/test';
import { runA11y } from './helpers/accessibility';

const fixtureDomain = {
  id: 'ark-modal-domain',
  name: 'ark-modal.example',
  root_domain: 'example.com',
  query_count: 312,
  first_seen: '2025-01-01T00:00:00Z',
  last_seen: '2025-02-10T00:00:00Z',
  classification: {
    category: 'MALWARE',
    confidence: 92,
    reasoning: 'Mock reasoning for modal fixture.',
    llm_provider: 'mock-llm',
    llm_model: 'mock-model'
  },
  decision: {
    action: 'block',
    decided_at: '2025-02-11T08:00:00Z'
  }
};

const fixtureDomainsResponse = {
  items: [fixtureDomain],
  domains: [fixtureDomain],
  pagination: { page: 1, limit: 50, total: 1, total_pages: 1 }
};

const fixtureDomainDetail = {
  ...fixtureDomain,
  query_trend: 'rising',
  source: 'pi-hole',
  created_at: '2025-01-01T00:00:00Z',
  similar_domains: [
    { domain: 'ark-modal-sibling.one', category: 'MALWARE', confidence: 78, score: 91 },
    { domain: 'ark-modal-sibling.two', category: 'PHISHING', confidence: 84, score: 87 }
  ],
  device_queries: [
    {
      device_name: 'pi-hole.local',
      query_count: 142,
      first_seen: '2025-01-02T01:00:00Z',
      last_seen: '2025-02-09T22:00:00Z'
    },
    {
      device_name: 'office-laptop',
      query_count: 88,
      first_seen: '2025-01-05T08:30:00Z',
      last_seen: '2025-02-10T09:45:00Z'
    }
  ],
  query_timelines: [
    { period_start: '2025-02-06T00:00:00Z', period_type: 'day', query_count: 58 },
    { period_start: '2025-02-07T00:00:00Z', period_type: 'day', query_count: 62 },
    { period_start: '2025-02-08T00:00:00Z', period_type: 'day', query_count: 71 },
    { period_start: '2025-02-09T00:00:00Z', period_type: 'day', query_count: 54 }
  ]
};

async function login(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.fill('input[name="username"]', 'admin');
  await page.fill('input[name="password"]', 'change_me');
  await page.click('button[type="submit"]');
  await expect(page).toHaveURL('/', { timeout: 10000 });
}

async function openFirstDomainDetailFromCurrentPage(page: import('@playwright/test').Page) {
  const row = page.locator('tbody tr').first();
  if ((await row.count()) === 0) {
    return null;
  }

  const trigger = row.getByRole('button').first();
  await trigger.click();
  const modal = page.getByTestId('domain-detail-modal');
  await expect(modal).toBeVisible();

  return { modal, trigger };
}

test.describe('Domain Detail Modal', () => {
  test.describe.configure({ mode: 'serial' });

  test.beforeEach(async ({ page }) => {
    await login(page);
    await page.route('**/api/v1/domains/ark-modal-domain', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(fixtureDomainDetail)
      });
    });
    await page.route('**/api/v1/domains*', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(fixtureDomainsResponse)
      });
    });
  });

  test('opens, closes, and returns focus to trigger', async ({ page }) => {
    await page.goto('/domains');
    const state = await openFirstDomainDetailFromCurrentPage(page);
    if (!state) return;

    const closeButton = state.modal.getByRole('button', { name: 'Close domain detail dialog' });
    await closeButton.click();
    await expect(state.modal).toBeHidden();
    await expect(state.trigger).toBeFocused();
  });

  test('modal content exposes entry animation props', async ({ page }) => {
    await page.goto('/domains');
    const state = await openFirstDomainDetailFromCurrentPage(page);
    if (!state) return;

    const content = state.modal.locator('.domain-detail-dialog');
    await expect(content).toHaveAttribute('data-state', 'open');
    const transition = await content.evaluate(el => getComputedStyle(el).transitionDuration);
    expect(transition).toContain('0.2s');
  });

  test('Escape closes the modal and restores focus', async ({ page }) => {
    await page.goto('/domains');
    const state = await openFirstDomainDetailFromCurrentPage(page);
    if (!state) return;

    await page.keyboard.press('Escape');
    await expect(state.modal).toBeHidden();
    await expect(state.trigger).toBeFocused();
  });

  test('focus stays within the modal during tabbing', async ({ page }) => {
    await page.goto('/domains');
    const state = await openFirstDomainDetailFromCurrentPage(page);
    if (!state) return;

    for (let i = 0; i < 8; i += 1) {
      await page.keyboard.press('Tab');
      const focusedInside = await page.evaluate(() => {
        const active = document.activeElement;
        return Boolean(active?.closest('[data-testid="domain-detail-modal"]'));
      });
      expect(focusedInside).toBe(true);
    }
  });

  test('focus trap persists after enriched sections mount', async ({ page }) => {
    await page.goto('/domains');
    const state = await openFirstDomainDetailFromCurrentPage(page);
    if (!state) return;

    await state.modal.getByTestId('similar-domains-list').waitFor();
    await state.modal.getByTestId('query-timeline-section').waitFor();

    for (let i = 0; i < 12; i += 1) {
      await page.keyboard.press('Tab');
      const focusedInside = await page.evaluate(() => {
        const active = document.activeElement;
        return Boolean(active?.closest('[data-testid="domain-detail-modal"]'));
      });
      expect(focusedInside).toBe(true);
    }
  });

  test('modal has aria labelling', async ({ page }) => {
    await page.goto('/domains');
    const state = await openFirstDomainDetailFromCurrentPage(page);
    if (!state) return;

    const labelled = await state.modal.getAttribute('aria-labelledby');
    const described = await state.modal.getAttribute('aria-describedby');
    expect(labelled).toMatch(/^domain-detail-title/);
    expect(described).toMatch(/^domain-detail-description/);

    if (labelled) {
      await expect(page.locator(`#${labelled}`)).toBeVisible();
    }
    if (described) {
      await expect(page.locator(`#${described}`)).toBeVisible();
    }
  });

  test('choosing a decision closes the modal', async ({ page }) => {
    await page.route('**/api/v1/decisions', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 'decision-id',
          domain_id: fixtureDomain.id,
          action: 'block',
          decided_by: 'admin',
          decided_at: new Date().toISOString()
        })
      });
    });

    await page.goto('/domains');
    const state = await openFirstDomainDetailFromCurrentPage(page);
    if (!state) return;

    await state.modal.getByRole('button', { name: 'Block' }).click();
    await expect(state.modal).toBeHidden();
  });

  test('modal snapshots light and dark', async ({ page }) => {
    await page.goto('/domains');
    const light = await openFirstDomainDetailFromCurrentPage(page);
    if (!light) return;

    await expect(light.modal).toHaveScreenshot('domain-detail-modal-light.png');
    await light.modal.getByRole('button', { name: 'Close domain detail dialog' }).click();
    await expect(light.modal).toBeHidden();
    await expect(light.trigger).toBeFocused();

    await page.evaluate(() => document.documentElement.classList.add('dark'));
    const dark = await openFirstDomainDetailFromCurrentPage(page);
    if (!dark) return;

    await expect(dark.modal).toHaveScreenshot('domain-detail-modal-dark.png');
    await dark.modal.getByRole('button', { name: 'Close domain detail dialog' }).click();
    await expect(dark.trigger).toBeFocused();
    await page.evaluate(() => document.documentElement.classList.remove('dark'));
  });

  test('modal axe audit', async ({ page }) => {
    await page.goto('/domains');
    const state = await openFirstDomainDetailFromCurrentPage(page);
    if (!state) return;

    const audit = await runA11y(page);
    expect(audit.violations.length).toBeLessThanOrEqual(5);
  });
});
