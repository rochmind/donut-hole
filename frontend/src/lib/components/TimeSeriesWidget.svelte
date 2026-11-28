<script lang="ts">
  import { browser } from '$app/environment';
  import { api } from '$lib/api/client';

  type TimeSeriesPeriod = 'day' | 'week' | 'month';

  type TimeSeriesItem = {
    date: string;
    category: string;
    request_count: number;
  };

  export let period: TimeSeriesPeriod = 'week';
  export let title = 'Request Volume';
  export let emptyMessage = 'No time-series data yet.';

  let items: TimeSeriesItem[] = [];
  let loading = true;
  let error: string | null = null;

  type TimeSeriesResponse = { items?: TimeSeriesItem[] };
  type TimeSeriesApi = typeof api & {
    getTimeSeries(period: TimeSeriesPeriod): Promise<TimeSeriesResponse>;
  };
  const client = api as TimeSeriesApi;

  $: dayCount = new Set(items.map((item) => item.date)).size;
  $: categoryCount = new Set(items.map((item) => item.category)).size;

  async function loadSeries() {
    loading = true;
    error = null;
    try {
      const response = await client.getTimeSeries(period);
      items = response?.items ?? [];
    } catch (err) {
      error = err instanceof Error ? err.message : 'Unable to load time series data';
      items = [];
    } finally {
      loading = false;
    }
  }

  if (browser) {
    loadSeries();
  }
</script>

<section class="time-series" aria-live="polite">
  <header class="ts-header">
    <div>
      <p class="eyebrow">Time Series</p>
      <h2>{title}</h2>
    </div>
    <div class="ts-meta">
      <span>{dayCount} {dayCount === 1 ? 'day' : 'days'}</span>
      <span>{categoryCount} {categoryCount === 1 ? 'category' : 'categories'}</span>
    </div>
  </header>

  {#if loading}
    <p class="status">Loading time-series data…</p>
  {:else if error}
    <p class="status error" role="alert">{error}</p>
  {:else if items.length === 0}
    <div class="empty-state" role="status">
      <p>{emptyMessage}</p>
    </div>
  {:else}
    <ul class="entries">
      {#each items as item}
        <li>
          <a class="entry-link" href={`/domains?category=${encodeURIComponent(item.category)}`}>
            <div class="row">
              <span class="date">{item.date}</span>
              <span class="category">{item.category} &rarr;</span>
            </div>
            <p class="count">{item.request_count.toLocaleString()} requests</p>
          </a>
        </li>
      {/each}
    </ul>
  {/if}
</section>

<style>
  :global(:root) {
    --ts-bg: var(--color-surface, #ffffff);
    --ts-border: var(--color-border, #e0e0e0);
    --ts-muted: var(--color-muted, #6b7280);
    --ts-error: var(--color-danger, #dc2626);
  }

  .time-series {
    background: var(--ts-bg);
    border: 1px solid var(--ts-border);
    border-radius: 12px;
    padding: 1.25rem;
    box-shadow: 0 8px 30px rgba(15, 23, 42, 0.05);
  }

  .ts-header {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 1rem;
    margin-bottom: 1rem;
  }

  .eyebrow {
    text-transform: uppercase;
    letter-spacing: 0.08em;
    font-size: 0.65rem;
    margin: 0;
    color: var(--ts-muted);
  }

  h2 {
    margin: 0;
    font-size: 1.1rem;
    font-weight: 600;
  }

  .ts-meta {
    display: flex;
    gap: 0.75rem;
    font-size: 0.75rem;
    color: var(--ts-muted);
  }

  .status {
    margin: 0;
    color: var(--ts-muted);
    font-size: 0.9rem;
  }

  .status.error {
    color: var(--ts-error);
  }

  .empty-state {
    padding: 2rem 1rem;
    text-align: center;
    color: var(--ts-muted);
  }

  .entries {
    list-style: none;
    padding: 0;
    margin: 0;
    display: flex;
    flex-direction: column;
    gap: 1rem;
  }

  .entries li {
    padding: 0.75rem 1rem;
    border-radius: 10px;
    border: 1px solid rgba(148, 163, 184, 0.3);
    background: rgba(15, 23, 42, 0.02);
  }

  .row {
    display: flex;
    justify-content: space-between;
    font-size: 0.85rem;
    color: var(--color-fg, #0f172a);
    margin-bottom: 0.35rem;
  }

  .category {
    font-weight: 600;
  }

  .count {
    margin: 0;
    font-weight: 600;
    color: var(--color-primary, #2563eb);
  }

  @media (max-width: 640px) {
    .time-series {
      padding: 1rem;
    }

    .row {
      flex-direction: column;
      gap: 0.25rem;
    }

    .ts-header {
      flex-direction: column;
      align-items: flex-start;
    }
  }

  .entry-link {
    display: block;
    text-decoration: none;
    color: inherit;
  }

  .entries li:hover {
    border-color: var(--color-primary, #2563eb);
  }
</style>
