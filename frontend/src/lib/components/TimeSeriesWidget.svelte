<script lang="ts">
  import { browser } from '$app/environment';
  import { api } from '$lib/api/client';
  import { auth } from '$lib/stores/auth';

  type TimeSeriesPeriod = 'day' | 'week' | 'month';

  type TimeSeriesItem = {
    date: string;
    category: string;
    request_count: number;
  };

  let {
    period = 'week' as TimeSeriesPeriod,
    title = 'Request Volume',
    emptyMessage = 'No time-series data yet.'
  }: {
    period?: TimeSeriesPeriod;
    title?: string;
    emptyMessage?: string;
  } = $props();

  let selectedPeriod = $state<TimeSeriesPeriod>(period);
  let items = $state<TimeSeriesItem[]>([]);
  let loading = $state(true);
  let error = $state<string | null>(null);
  let dateOrder = $state<'desc' | 'asc'>('desc');
  let sortOrder = $state<'desc' | 'asc'>('desc');

  type TimeSeriesResponse = { items?: TimeSeriesItem[] };
  type TimeSeriesApi = typeof api & {
    getTimeSeries(period: TimeSeriesPeriod): Promise<TimeSeriesResponse>;
  };
  const client = api as TimeSeriesApi;

  let sortedItems = $derived(
    [...items].sort((a, b) => {
      if (a.date !== b.date) {
        return dateOrder === 'desc' ? b.date.localeCompare(a.date) : a.date.localeCompare(b.date);
      }
      return sortOrder === 'desc' ? b.request_count - a.request_count : a.request_count - b.request_count;
    })
  );
  let dayCount = $derived(new Set(items.map((item) => item.date)).size);
  let categoryCount = $derived(new Set(items.map((item) => item.category)).size);

  async function loadSeries() {
    loading = true;
    error = null;
    try {
      const response = await client.getTimeSeries(selectedPeriod);
      items = response?.items ?? [];
    } catch (err) {
      error = err instanceof Error ? err.message : 'Unable to load time series data';
      items = [];
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    if (!browser) return;
    const unsubscribe = auth.subscribe((state) => {
      if (!state.loading && state.isAuthenticated) {
        loadSeries();
      }
    });
    return unsubscribe;
  });
</script>

<section class="time-series" aria-live="polite">
  <header class="ts-header">
    <div>
      <p class="eyebrow">Time Series</p>
      <h2>{title}</h2>
    </div>
    <div class="ts-meta">
      <div class="period-toggle" role="group" aria-label="Time series period">
        {#each (['day', 'week', 'month'] as const) as opt}
          <button
            type="button"
            class="period-btn"
            class:active={selectedPeriod === opt}
            aria-pressed={selectedPeriod === opt}
            onclick={() => (selectedPeriod = opt)}
          >
            {opt === 'day' ? 'Day' : opt === 'week' ? 'Week' : 'Month'}
          </button>
        {/each}
      </div>
      <span>{dayCount} {dayCount === 1 ? 'day' : 'days'}</span>
      <span>{categoryCount} {categoryCount === 1 ? 'category' : 'categories'}</span>
      <button
        type="button"
        class="sort-toggle-btn"
        onclick={() => (dateOrder = dateOrder === 'desc' ? 'asc' : 'desc')}
        title={dateOrder === 'desc' ? 'Dates sorted newest first' : 'Dates sorted oldest first'}
      >
        {dateOrder === 'desc' ? '↓ Newest' : '↑ Oldest'}
      </button>
      <button
        type="button"
        class="sort-toggle-btn"
        onclick={() => (sortOrder = sortOrder === 'desc' ? 'asc' : 'desc')}
        title={sortOrder === 'desc' ? 'Sorted descending (highest requests first)' : 'Sorted ascending (lowest requests first)'}
      >
        {sortOrder === 'desc' ? '↓ High–Low' : '↑ Low–High'}
      </button>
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
    <ul class="entries" class:scrollable={sortedItems.length > 10}>
      {#each sortedItems as item}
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
    align-items: center;
    flex-wrap: wrap;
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

  .sort-toggle-btn {
    padding: 0.25rem 0.6rem;
    font-size: 0.75rem;
    font-weight: 500;
    border: 1px solid var(--ts-border);
    border-radius: 6px;
    background: var(--ts-bg);
    color: var(--color-fg, #0f172a);
    cursor: pointer;
    white-space: nowrap;
  }

  .sort-toggle-btn:hover {
    background: rgba(148, 163, 184, 0.15);
  }
  .entries.scrollable {
    max-height: 26rem;
    overflow-y: auto;
    padding-right: 0.25rem;
    scrollbar-width: thin;
  }

  .period-toggle {
    display: inline-flex;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm, 6px);
    overflow: hidden;
    background: var(--color-surface);
  }

  .period-btn {
    border: none;
    background: transparent;
    color: var(--color-muted);
    padding: 0.25rem 0.6rem;
    font-size: 0.75rem;
    font-weight: 500;
    cursor: pointer;
    transition: background 150ms ease, color 150ms ease;
  }

  .period-btn:hover {
    color: var(--color-fg);
  }

  .period-btn.active {
    background: var(--color-fg);
    color: var(--color-surface);
  }
</style>
