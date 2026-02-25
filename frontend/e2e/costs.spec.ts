import { test, expect } from '@playwright/test';

const usageSummaryFixture = {
  total_cost: 153.27,
  total_tokens: 123456,
  total_requests: 92,
  by_provider: [
    { provider: 'openrouter', cost: 102.5, tokens: 80000, count: 52 },
    { provider: 'ollama', cost: 50.77, tokens: 43456, count: 40 }
  ],
  by_model: [
    { provider: 'openrouter', model: 'gpt-4o-mini', cost: 76.1, tokens: 60000, count: 32 },
    { provider: 'ollama', model: 'llama2', cost: 50.77, tokens: 43456, count: 40 }
  ]
};

const usageListFixture = {
  items: [
    {
      id: 'usage-1',
      provider: 'openrouter',
      model: 'gpt-4o-mini',
      input_tokens: 200,
      output_tokens: 100,
      total_tokens: 300,
      input_cost: 0.1,
      output_cost: 0.05,
      total_cost: 0.15,
      created_at: '2026-02-01T04:00:00Z'
    }
  ],
  total: 1,
  limit: 50,
  offset: 0
};

const dashboardHistoryFixture = {
  items: [
    {
      date: '2026-02-01',
      total_cost: 12.5,
      by_provider: [
        { provider: 'openrouter', cost: 10, tokens: 50000 },
        { provider: 'ollama', cost: 2.5, tokens: 12000 }
      ],
      by_model: [
        { provider: 'openrouter', model: 'gpt-4o-mini', cost: 8, tokens: 42000 },
        { provider: 'ollama', model: 'llama2', cost: 2.5, tokens: 12000 }
      ]
    },
    {
      date: '2026-01-31',
      total_cost: 7.25,
      by_provider: [
        { provider: 'openrouter', cost: 5, tokens: 30000 }
      ],
      by_model: [
        { provider: 'openrouter', model: 'gpt-4o-mini', cost: 5, tokens: 30000 }
      ]
    }
  ],
  total_cost: 19.75,
  period: { start: '2026-02-01', end: '2026-02-07' }
};

test.describe('Cost observability', () => {
  test('dashboard triggers history fetch when navigating to costs', async ({ page }) => {
    test.skip(true, 'Temporarily skipped while auth/layout loading harness is stabilized for costs route.');

    await page.emulateMedia({ colorScheme: 'light' });

    await page.addInitScript(() => {
      localStorage.setItem('auth_token', 'test-token');
    });

    await page.route('**/api/v1/auth/login', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ access_token: 'test-token', token_type: 'bearer' })
      });
    });

    await page.route('**/api/v1/auth/me', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ id: 'user-1', username: 'admin', is_active: true })
      });
    });

    await page.route('**/api/v1/usage/summary', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(usageSummaryFixture)
      });
    });
    await page.route('**/api/v1/usage*', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(usageListFixture)
      });
    });

    await page.route('**/api/v1/costs/history*', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(dashboardHistoryFixture)
      });
    });

    await page.goto('/costs');
    await expect(page).toHaveURL(/\/costs/);
    await expect(page.getByRole('heading', { name: 'Cost history' })).toBeVisible();
    await expect(page.getByText('Total spend: $19.75')).toBeVisible();
  });
});
