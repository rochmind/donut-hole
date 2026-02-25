import { test, expect } from '@playwright/test';
import { runA11y } from './helpers/accessibility';
import { login } from './helpers/auth';

test.describe('Domain List', () => {
  test.beforeEach(async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'light' });
    await login(page);
    await page.evaluate(() => {
      localStorage.removeItem('theme-mode');
      document.documentElement.classList.remove('dark');
      document.documentElement.classList.remove('high-contrast');
    });
  });

  test('displays domain list page', async ({ page }) => {
    await page.goto('/domains');
    
    await expect(page.locator('h1')).toContainText('Domains');
  });

  test('shows loading skeleton while fetching domains', async ({ page }) => {
    const fixtureResponse = {
      items: [
        {
          id: 'loading-domain',
          name: 'loading-speed.example',
          root_domain: 'loading-speed.example',
          query_count: 12,
          classification: { category: 'TRACKING', confidence: 76 },
          decision: { action: 'block' },
          created_at: '2025-01-01T00:00:00Z'
        }
      ],
      pagination: { page: 1, limit: 50, total: 1, total_pages: 1 }
    };

    await page.route('**/api/v1/domains*', route => {
      setTimeout(() => {
        route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(fixtureResponse)
        });
      }, 400);
    });

    await page.goto('/domains');
    await expect(page.locator('.domain-list.loading-state .loading-state-inner')).toBeVisible();
    await expect(page.locator('.domain-list .skeleton-row')).toHaveCount(4);

    await expect(page.locator('tbody tr')).toHaveCount(1);
  });

  test('pagination controls render', async ({ page }) => {
    await page.goto('/domains');
    await expect(page.getByRole('button', { name: 'Previous page' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Next page' })).toBeVisible();
  });

  test('filter by category pill updates URL', async ({ page }) => {
    await page.goto('/domains');
    const categoryGroup = page.getByRole('group', { name: 'Filter by category' });
    const target = categoryGroup.locator('button:not(:has-text("All"))').first();
    await target.click();
    await expect(target).toHaveAttribute('aria-pressed', 'true');
    await expect(page).toHaveURL(/category=/);
  });

  test('clear category filter by selecting All pill', async ({ page }) => {
    await page.goto('/domains?category=TRACKING');
    const categoryGroup = page.getByRole('group', { name: 'Filter by category' });
    const trackingPill = categoryGroup.getByRole('button', { name: 'Tracking', exact: true });
    await expect(trackingPill).toHaveAttribute('aria-pressed', 'true');
    const allButton = categoryGroup.getByRole('button', { name: 'All', exact: true });
    await allButton.click();
    await expect(allButton).toHaveAttribute('aria-pressed', 'true');
    await expect(page).not.toHaveURL(/category=/);
  });

  test('category filter persists from URL params', async ({ page }) => {
    await page.goto('/domains?category=TRACKING');
    const categoryGroup = page.getByRole('group', { name: 'Filter by category' });
    await expect(categoryGroup.getByRole('button', { name: 'Tracking', exact: true })).toHaveAttribute('aria-pressed', 'true');
  });

  test('category filter and sort apply together', async ({ page }) => {
    await page.goto('/domains?category=TRACKING&sort=query_count&order=asc');
    await expect(page).toHaveURL(/category=TRACKING/);
    await expect(page).toHaveURL(/sort=query_count/);
    await expect(page.locator('h1')).toContainText('Domains');
  });

  test('status filter updates URL and persists', async ({ page }) => {
    await page.goto('/domains');
    const statusGroup = page.getByRole('group', { name: 'Filter by status' });
    await expect(statusGroup.getByRole('button', { name: 'Trusted', exact: true })).toHaveCount(0);
    const blockedPill = statusGroup.getByRole('button', { name: 'Blocked', exact: true });
    await blockedPill.click();
    await expect(blockedPill).toHaveAttribute('aria-pressed', 'true');
    await expect(page).toHaveURL(/status=blocked/);

    await page.goto('/domains?status=allowed');
    const statusGroupReload = page.getByRole('group', { name: 'Filter by status' });
    const allowedPill = statusGroupReload.getByRole('button', { name: 'Allowed', exact: true });
    await expect(allowedPill).toHaveAttribute('aria-pressed', 'true');
  });

  test('search input is debounced and persisted in URL', async ({ page }) => {
    await page.goto('/domains');
    await page.fill('#domain-search', 'exa');
    await page.fill('#domain-search', 'example');
    await page.waitForTimeout(350);
    await expect(page).toHaveURL(/search=example/);
  });

  test('search filters survive a manual reload', async ({ page }) => {
    await page.goto('/domains');
    await page.fill('#domain-search', 'refresh-parity');
    await page.waitForTimeout(350);
    await expect(page).toHaveURL(/search=refresh-parity/);

    await page.reload();
    await expect(page.locator('#domain-search')).toHaveValue('refresh-parity');
  });

  test('status and search can be combined', async ({ page }) => {
    await page.goto('/domains');
    const statusGroup = page.getByRole('group', { name: 'Filter by status' });
    const allowedPill = statusGroup.getByRole('button', { name: 'Allowed', exact: true });
    await allowedPill.click();
    await page.fill('#domain-search', 'test');
    await page.waitForTimeout(350);
    await expect(page).toHaveURL(/status=allowed/);
    await expect(page).toHaveURL(/search=test/);
  });

  test('bulk action bar visibility and confirmation cancel', async ({ page }) => {
    await page.goto('/domains');
    const rowCheckboxes = page.locator('input[aria-label^="Select domain "]');
    if (await rowCheckboxes.count() === 0) return;

    await rowCheckboxes.first().check();
    const actionBar = page.getByLabel('Bulk action bar');
    await expect(actionBar).toBeVisible();
    await expect(page.getByLabel('Bulk action confirmation dialog')).toBeHidden();
    await expect(actionBar).toHaveScreenshot('domains-bulk-bar-light.png');

    await page.getByRole('button', { name: 'Block All' }).click();
    const dialog = page.getByLabel('Bulk action confirmation dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog).toHaveScreenshot('domains-bulk-dialog-light.png');
    await page.getByRole('button', { name: 'Cancel' }).click();
    await expect(dialog).toBeHidden();
  });

  test('bulk confirmation dialog shows totals and breakdown', async ({ page }) => {
    await page.goto('/domains');
    const checkboxes = page.locator('input[aria-label^="Select domain "]');
    if ((await checkboxes.count()) < 2) return;

    await checkboxes.nth(0).check();
    await checkboxes.nth(1).check();

    await page.getByRole('button', { name: 'Block All' }).click();
    const dialog = page.getByLabel('Bulk action confirmation dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog.getByTestId('bulk-total')).toContainText('2 total');
    const breakdown = dialog.getByTestId('bulk-breakdown');
    await expect(breakdown).toContainText('Category breakdown');
    await dialog.getByRole('button', { name: 'Cancel' }).click();
    await expect(dialog).toBeHidden();
  });

  test('bulk action bar exposes transition duration', async ({ page }) => {
    await page.goto('/domains');
    const rowCheckboxes = page.locator('input[aria-label^="Select domain "]');
    if (await rowCheckboxes.count() === 0) return;

    await rowCheckboxes.first().check();
    const actionBar = page.getByLabel('Bulk action bar');
    await expect(actionBar).toBeVisible();
    const transition = await actionBar.evaluate(el => getComputedStyle(el).transitionDuration);
    expect(transition).toContain('0.2s');
  });

  test('clicking a domain opens detail modal', async ({ page }) => {
    await page.goto('/domains');
    const domainLink = page.locator('tbody tr button[aria-label^="View details for"]').first();
    if (!(await domainLink.count())) return;

    await domainLink.click();
    await expect(page.getByTestId('domain-detail-modal')).toBeVisible();
  });

  test('choosing decision from domains list closes detail modal', async ({ page }) => {
    await page.goto('/domains');
    const domainLink = page.locator('tbody tr button[aria-label^="View details for"]').first();
    if (!(await domainLink.count())) return;

    await domainLink.click();
    const modal = page.getByTestId('domain-detail-modal');
    await expect(modal).toBeVisible();
    await modal.getByRole('button', { name: 'Approve' }).click();
    await expect(modal).toBeHidden();
  });

  test('bulk action request payload and confirmation', async ({ page }) => {
    await page.route('**/api/v1/domains/bulk-decision', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ message: 'done', updated: 1 })
      });
    });

    await page.goto('/domains');
    const rowCheckboxes = page.locator('input[aria-label^="Select domain "]');
    if (await rowCheckboxes.count() === 0) return;

    await rowCheckboxes.first().check();
    await page.getByRole('button', { name: 'Allow All' }).click();
    await page.getByRole('button', { name: 'Confirm' }).click();
    await expect(page.getByLabel('Bulk action bar')).toBeHidden();
  });

  test('bulk progress and toast stay visible after partial failure', async ({ page }) => {
    const fixtureDomains = Array.from({ length: 15 }, (_, index) => ({
      id: `00000000-0000-0000-0000-0000000000${(index + 1).toString().padStart(2, '0')}`,
      name: `fixture-domain-${index + 1}.example`,
      root_domain: 'fixture.example',
      query_count: 10 + index,
      query_trend: 'stable',
      source: 'fixture',
      first_seen: '2025-01-01T00:00:00Z',
      last_seen: '2025-02-01T00:00:00Z',
      created_at: '2025-01-01T00:00:00Z',
      classification: {
        category: ['MALWARE', 'TRACKING', 'PHISHING', 'ADULT', 'GAMING'][index % 5],
        confidence: 60 + index,
      },
    }));

    const fixtureResponse = {
      items: fixtureDomains,
      pagination: { page: 1, limit: 50, total: fixtureDomains.length, total_pages: 1 }
    };

    let chunkCalls = 0;
    await page.route('**/api/v1/domains/bulk-decision', async route => {
      chunkCalls += 1;
      const body = JSON.parse(route.request().postData() ?? '{}');
      if (chunkCalls === 1) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ updated: body.domain_ids.length })
        });
        return;
      }

      await route.fulfill({
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'simulated partial failure' })
      });
    });

    await page.route('**/api/v1/domains*', route => {
      if (route.request().url().includes('/bulk-decision')) {
        return route.continue();
      }
      if (route.request().method() !== 'GET') {
        return route.continue();
      }
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(fixtureResponse)
      });
    });

    await page.goto('/domains');
    const checkboxList = page.locator('input[aria-label^="Select domain "]');
    await expect(checkboxList).toHaveCount(fixtureDomains.length);
    for (let i = 0; i < fixtureDomains.length; i += 1) {
      await checkboxList.nth(i).check();
    }

    await page.getByRole('button', { name: 'Block All' }).click();
    await page.getByRole('button', { name: 'Confirm' }).click();

    const progress = page.getByTestId('bulk-progress');
    await expect(progress).toBeVisible();
    await expect(progress).toContainText('Processing 15 of 15 selected');
    await expect(progress).toContainText('10 succeeded');
    await expect(progress).toContainText('5 failed');

    const toast = page.getByTestId('bulk-action-toast');
    await expect(toast).toBeVisible();
    await expect(toast).toContainText('10 succeeded');
    await expect(toast).toContainText('5 failed');
    await expect(toast).toContainText('Failed entries remain selected for retry.');

    await expect(page.getByLabel('Bulk action bar')).toContainText('5 selected');
    await expect(page.locator('input[aria-label^="Select domain "]:checked')).toHaveCount(5);
  });

  test('bulk confirmation dialog closes on Escape', async ({ page }) => {
    await page.goto('/domains');
    const rowCheckboxes = page.locator('input[aria-label^="Select domain "]');
    if (await rowCheckboxes.count() === 0) return;

    await rowCheckboxes.first().check();
    await page.getByRole('button', { name: 'Trust All' }).click();
    const dialog = page.getByLabel('Bulk action confirmation dialog');
    await expect(dialog).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
  });

  test('reduced-motion preference disables bulk bar transitions', async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    const fixtureResponse = {
      items: [
        {
          id: 'reduce-motion-site',
          name: 'reduce-motion.example',
          root_domain: 'reduce-motion.example',
          query_count: 7,
          classification: { category: 'TRACKING', confidence: 48 },
          decision: { action: 'allow' },
          created_at: '2025-01-01T00:00:00Z'
        }
      ],
      pagination: { page: 1, limit: 50, total: 1, total_pages: 1 }
    };

    await page.route('**/api/v1/domains*', (route) => {
      if (route.request().url().includes('/bulk-decision') || route.request().method() !== 'GET') {
        return route.continue();
      }
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(fixtureResponse)
      });
    });

    await page.goto('/domains');
    const checkbox = page.locator('input[aria-label^="Select domain "]');
    await checkbox.first().check();
    const actionBar = page.getByLabel('Bulk action bar');
    await expect(actionBar).toBeVisible();
    const transitionDuration = await actionBar.evaluate((el) => getComputedStyle(el).transitionDuration);
    expect(transitionDuration).toContain('0s');
  });

  test('domains controls snapshot and axe audit', async ({ page }) => {
    await page.goto('/domains');
    await expect(page.locator('h1')).toHaveText('Domains');
    await expect(page.getByRole('group', { name: 'Filter by status' })).toBeVisible();
    await expect(page.getByRole('group', { name: 'Filter by category' })).toBeVisible();
    await runA11y(page);
  });

  test('sort domains', async ({ page }) => {
    await page.goto('/domains');
    const sortButton = page.getByRole('button', { name: 'Sort by name' });
    await sortButton.click();
    await expect(page).toHaveURL(/sort=name/);
    await expect(page).toHaveURL(/order=asc/);

    await sortButton.click();
    await expect(page).toHaveURL(/order=desc/);
  });

  test('sort state persists from URL params', async ({ page }) => {
    await page.goto('/domains?sort=created_at&order=desc&page=1');
    await expect(page).toHaveURL(/sort=created_at/);
    await expect(page).toHaveURL(/order=desc/);
    await expect(page.locator('h1')).toContainText('Domains');
  });

  test('keyboard skip link lands inside main content', async ({ page }) => {
    await page.goto('/domains');
    const skipLink = page.getByRole('link', { name: 'Skip to main content' });
    await skipLink.focus();
    await page.keyboard.press('Enter');
    await expect(page.locator('main#main-content')).toBeFocused();
    await page.keyboard.press('Tab');
    const focusInMain = await page.evaluate(() => {
      const active = document.activeElement;
      return Boolean(active && active.closest('main#main-content'));
    });
    expect(focusInMain).toBe(true);
  });

  test('arrow keys move focus between domain rows', async ({ page }) => {
    await page.goto('/domains');
    const rowButtons = page.locator('tbody tr button[aria-label^="View details for"]');
    if ((await rowButtons.count()) < 2) return;

    await rowButtons.first().focus();
    await page.keyboard.press('ArrowDown');
    await expect(rowButtons.nth(1)).toBeFocused();
    await page.keyboard.press('ArrowUp');
    await expect(rowButtons.first()).toBeFocused();
  });

  test('Enter and Space activate domain detail modal', async ({ page }) => {
    await page.goto('/domains');
    const rowButton = page.locator('tbody tr button[aria-label^="View details for"]').first();
    if (!(await rowButton.count())) return;

    await rowButton.focus();
    await page.keyboard.press('Enter');
    const modal = page.getByTestId('domain-detail-modal');
    await expect(modal).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(modal).toBeHidden();

    await rowButton.focus();
    await page.keyboard.press(' ');
    await expect(modal).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(modal).toBeHidden();
  });

  test('focus-visible outlines appear on interactive controls', async ({ page }) => {
    await page.goto('/domains');
    const sortButton = page.getByRole('button', { name: 'Sort by name' });
    await sortButton.focus();
    const outlineStyle = await sortButton.evaluate((button) => getComputedStyle(button).outlineStyle);
    expect(outlineStyle).not.toBe('none');
  });

  test('inline domain toggle button shows correct initial state', async ({ page }) => {
    const fixtureResponse = {
      items: [
        {
          id: 'test-undecided',
          name: 'test-undecided.com',
          root_domain: 'test-undecided.com',
          query_count: 45,
          classification: { category: 'MALWARE', confidence: 92 },
          decision: null,
          created_at: '2025-02-01T00:00:00Z'
        },
        {
          id: 'test-blocked',
          name: 'test-blocked.com',
          root_domain: 'test-blocked.com',
          query_count: 23,
          classification: { category: 'TRACKING', confidence: 78 },
          decision: { action: 'block', decided_at: '2025-02-01T10:00:00Z' },
          created_at: '2025-02-01T00:00:00Z'
        },
        {
          id: 'test-allowed',
          name: 'test-allowed.com',
          root_domain: 'test-allowed.com',
          query_count: 56,
          classification: { category: 'LEGITIMATE', confidence: 88 },
          decision: { action: 'allow', decided_at: '2025-02-01T11:00:00Z' },
          created_at: '2025-02-01T00:00:00Z'
        }
      ],
      pagination: { page: 1, limit: 50, total: 3, total_pages: 1 }
    };

    await page.route('**/api/v1/domains*', route => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(fixtureResponse)
      });
    });

    await page.goto('/domains');
    await page.waitForSelector('tbody tr');

    const toggleButtons = page.locator('button.action-toggle');

    // Verify undecided domain shows "Block"
    await expect(toggleButtons.nth(0)).toHaveText('Block');
    await expect(toggleButtons.nth(0)).toHaveAttribute('title', 'Click to block');

    // Verify blocked domain shows "Blocked"
    await expect(toggleButtons.nth(1)).toHaveText('Blocked');
    await expect(toggleButtons.nth(1)).toHaveClass(/blocked/);
    await expect(toggleButtons.nth(1)).toHaveAttribute('title', 'Click to unblock');

    // Verify allowed domain shows "Allowed"
    await expect(toggleButtons.nth(2)).toHaveText('Allowed');
    await expect(toggleButtons.nth(2)).toHaveClass(/allowed/);
    await expect(toggleButtons.nth(2)).toHaveAttribute('title', 'Click to unblock');
  });

  test('inline toggle button triggers decision API', async ({ page }) => {
    const fixtureResponse = {
      items: [{
        id: 'api-call-test',
        name: 'api-call-test.com',
        root_domain: 'api-call-test.com',
        query_count: 34,
        classification: { category: 'MALWARE', confidence: 92 },
        decision: null,
        created_at: '2025-02-01T00:00:00Z'
      }],
      pagination: { page: 1, limit: 50, total: 1, total_pages: 1 }
    };

    let decisionApiCalled = false;
    let decisionPayload: any = null;

    await page.route('**/api/v1/domains*', route => {
      if (route.request().method() === 'POST' && route.request().url().includes('decision')) {
        decisionApiCalled = true;
        decisionPayload = route.request().postDataJSON();
        route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            id: 'test-decision-id',
            action: 'block',
            decided_at: '2025-02-02T10:00:00Z'
          })
        });
      } else {
        route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(fixtureResponse)
        });
      }
    });

    await page.goto('/domains');
    await page.waitForSelector('tbody tr');

    const toggleButton = page.locator('button.action-toggle').first();
    await toggleButton.click();

    // Verify API was called
    await expect.poll(async () => decisionApiCalled, { timeout: 5000 }).toBeTruthy();

    // Verify correct payload was sent
    expect(decisionPayload.action).toBe('block');
  });

  test('toggle button shows loading spinner during API call', async ({ page }) => {
    const fixtureResponse = {
      items: [{
        id: 'loading-test',
        name: 'loading-test.com',
        root_domain: 'loading-test.com',
        query_count: 23,
        classification: { category: 'TRACKING', confidence: 78 },
        decision: null,
        created_at: '2025-02-01T00:00:00Z'
      }],
      pagination: { page: 1, limit: 50, total: 1, total_pages: 1 }
    };

    let apiCallStarted = false;

    await page.route('**/api/v1/domains*', route => {
      if (route.request().method() === 'POST' && route.request().url().includes('decision')) {
        apiCallStarted = true;
        setTimeout(() => {
          route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({
              id: 'test-decision-id',
              action: 'block',
              decided_at: '2025-02-02T10:00:00Z'
            })
          });
        }, 1000);
      } else {
        route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(fixtureResponse)
        });
      }
    });

    await page.goto('/domains');
    await page.waitForSelector('tbody tr');

    const toggleButton = page.locator('button.action-toggle').first();

    // Click button
    await toggleButton.click();

    // Wait for API call to start
    await expect.poll(async () => apiCallStarted, { timeout: 5000 }).toBeTruthy();

    // Verify spinner is visible
    await expect(toggleButton.locator('.spinner')).toBeVisible();

    // Verify button is disabled during loading
    await expect(toggleButton).toBeDisabled();
  });
});
