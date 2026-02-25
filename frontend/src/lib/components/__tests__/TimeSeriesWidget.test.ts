import { screen, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, test, vi } from 'vitest';

import TimeSeriesWidget from '../TimeSeriesWidget.svelte';
import { api } from '$lib/api/client';
import { renderWithTheme } from '$lib/test/helpers/render';

const mockItems = [
  { date: '2026-02-22', category: 'Trackers', request_count: 12 },
  { date: '2026-02-22', category: 'Legitimate', request_count: 8 },
  { date: '2026-02-23', category: 'Trackers', request_count: 4 }
];

describe('TimeSeriesWidget', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  test('renders a series for each record', async () => {
    vi.spyOn(api, 'getTimeSeries').mockResolvedValue({ items: mockItems });
    renderWithTheme(TimeSeriesWidget);

    await waitFor(() => {
      expect(screen.getAllByText('Trackers').length).toBeGreaterThanOrEqual(2);
    });

    expect(screen.getByText('Legitimate')).toBeVisible();
    expect(screen.getAllByText(/requests$/i).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText('2 days')).toBeInTheDocument();
  });

  test('shows empty state when no data is present', async () => {
    vi.spyOn(api, 'getTimeSeries').mockResolvedValue({ items: [] });
    renderWithTheme(TimeSeriesWidget);

    await waitFor(() => {
      expect(screen.getByText('No time-series data yet.')).toBeVisible();
    });
  });

  test('renders error state gracefully', async () => {
    vi.spyOn(api, 'getTimeSeries').mockRejectedValue(new Error('Server offline'));
    renderWithTheme(TimeSeriesWidget);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Server offline');
    });
  });
});
