<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { api } from '$lib/api/client';
  import DomainList from '$lib/components/DomainList.svelte';
  import DomainDetailModal from '$lib/components/DomainDetailModal.svelte';
  import BulkActionBar from '$lib/components/BulkActionBar.svelte';
  import { show, snackbar } from '$lib/utils/toast';
  import Radar from 'lucide-svelte/icons/radar';
  import BrainCircuit from 'lucide-svelte/icons/brain-circuit';
  import Loader2 from 'lucide-svelte/icons/loader-2';
  import Search from 'lucide-svelte/icons/search';
  import {
    CATEGORY_FILTER_OPTIONS,
    STATUS_OPTIONS,
    parseFilterState,
    syncFiltersToUrl,
    buildApiFilters,
    type CategoryFilterValue,
    type DomainSortField,
    type FilterGroup,
    type FilterSortOrder,
    type FilterState,
    type FilterStatus
  } from '$lib/state/filters';
  
  let domains: any[] = $state([]);
  let loading = $state(true);
  let selected: string[] = $state([]);
  let selectedDomain: any = $state(null);
  let modalOpen = $state(false);
  let pagination = $state({ page: 1, limit: 50, total: 0, total_pages: 0 });
  let ingesting = $state(false);
  let analyzing = $state(false);
  let bulkLoading = $state(false);
  let bulkError = $state('');
  let sort = $state<DomainSortField>('created_at');
  let order = $state<FilterSortOrder>('desc');
  let category = $state<CategoryFilterValue[]>([]);
  let status = $state<FilterStatus>('ALL');
  let group = $state<FilterGroup>('none');
  let search = $state('');
  let device = $state('');
  let devices = $state<string[]>([]);
  let initialPage = $state(1);
  let initialLoad = $state(false);
  let selectedCategoryBreakdown: { category: string; count: number }[] = $state([]);

  $effect(() => {
    const breakdown = new Map<string, number>();
    for (const domain of domains) {
      if (!selected.includes(domain.id)) continue;
      const key = domain.classification?.category ?? 'Unclassified';
      breakdown.set(key, (breakdown.get(key) ?? 0) + 1);
    }
    selectedCategoryBreakdown = Array.from(breakdown.entries()).map(([category, count]) => ({ category, count }));
  });

  const useFixtureDomains = import.meta.env.VITE_E2E_FIXTURES === 'true';
  const fixtureDomain = {
    id: 'fixture-domain-ark-ui',
    name: 'fixture.ark-ui.local',
    root_domain: 'fixture.ark-ui.local',
    query_count: 312,
    first_seen: '2025-01-01T00:00:00Z',
    last_seen: '2025-02-01T00:00:00Z',
    classification: {
      category: 'MALWARE',
      confidence: 89,
      reasoning: 'Fixture reasoning for automated tests.',
      llm_provider: 'mock-llm',
      llm_model: 'mock-model'
    },
    decision: {
      action: 'block',
      decided_at: '2025-02-02T10:00:00Z'
    }
  };

  $effect(() => {
    if (initialLoad) return;

    const filters = parseFilterState(page.url.searchParams);
    sort = filters.sort;
    order = filters.order;
    category = filters.category;
    status = filters.status;
    search = filters.search;
    device = filters.device;
    group = filters.group;
    initialPage = filters.page;

    initialLoad = true;
    loadDomains(initialPage);
    api.getDevices().then((list) => {
      devices = Array.isArray(list) ? list : [];
    }).catch(() => {});
  });

  async function updateUrlParams(nextPage: number) {
    const params = new URLSearchParams(page.url.searchParams);
    syncFiltersToUrl(params, { sort, order, category, status, search, device, group }, nextPage);
    await goto(`/domains?${params.toString()}`, { replaceState: true, noScroll: true });
  }
  
  async function loadDomains(page = 1) {
    loading = true;
    try {
      const filterState: FilterState = { sort, order, category, status, search, device, group };
      const result = await api.getDomains({
        page,
        limit: 50,
        ...buildApiFilters(filterState)
      });
      // API returns result.items, fallback to result.domains for compatibility
      domains = result.items || result.domains || [];
      pagination = result.pagination;
    } catch (e) {
      console.error('Failed to load domains:', e);
    } finally {
      loading = false;
    }
  }
  
  function getErrorMessage(value: unknown) {
    if (value instanceof Error) return value.message;
    if (typeof value === 'string') return value;
    try {
      return JSON.stringify(value);
    } catch {
      return 'Unexpected error';
    }
  }

  async function triggerIngest() {
    ingesting = true;
    snackbar('Fetching domains from Pi-hole...');
    try {
      const result = await api.ingestDomains();
      show(result.message || `Ingested ${result.count} domains`, 'success');
      await loadDomains();
    } catch (e) {
      const errorMessage = getErrorMessage(e);
      console.error('Failed to ingest domains:', e);
      show(`Failed to ingest domains: ${errorMessage}`, 'error');
    } finally {
      ingesting = false;
    }
  }

  async function triggerAnalyze() {
    analyzing = true;
    snackbar('Analyzing domains...');
    try {
      const result = await api.analyzeAllDomains();
      show(result.message || `Analyzed ${result.analyzed} domains`, 'success');
      await loadDomains();
    } catch (e) {
      const errorMessage = getErrorMessage(e);
      console.error('Failed to analyze domains:', e);
      show(`Failed to analyze domains: ${errorMessage}`, 'error');
    } finally {
      analyzing = false;
    }
  }
  
  let detailModalTrigger: HTMLElement | null = null;

  function captureDetailModalTrigger() {
    if (typeof document !== 'undefined' && document.activeElement instanceof HTMLElement) {
      detailModalTrigger = document.activeElement;
    }
  }

  function restoreDetailModalFocus() {
    detailModalTrigger?.focus();
    detailModalTrigger = null;
  }

  function handleDetailModalClose() {
    modalOpen = false;
    selectedDomain = null;
    restoreDetailModalFocus();
  }

  function handleView(id: string) {
    const domain = domains.find(d => d.id === id);
    if (domain) {
      captureDetailModalTrigger();
      selectedDomain = domain;
      modalOpen = true;
    }
  }
  
  async function handleDecide(payload: { id: string | undefined; action: string }) {
    const { id, action } = payload;
    try {
      if (!id) return;
      await api.setDecision(id, action);
      await loadDomains(pagination.page);
      modalOpen = false;
      selectedDomain = null;
    } catch (e) {
      console.error('Failed to create decision:', e);
    }
  }

  async function handleClassify(id?: string) {
    analyzing = true;
    try {
      if (!id) return;
      await api.classifyDomain(id);
      await loadDomains(pagination.page);
      // Refresh selected domain data
      const domain = domains.find(d => d.id === id);
      if (domain) selectedDomain = domain;
    } catch (e) {
      console.error('Failed to classify domain:', e);
    } finally {
      analyzing = false;
    }
  }
  
  type BulkProgressState = {
    total: number;
    processed: number;
    success: number;
    failure: number;
  };

  async function handleBulkAction(
    action: 'block' | 'allow' | 'category',
    progressCallback?: (state: BulkProgressState) => void,
    category?: string
  ) {
    const chunkSize = 10;
    const domainIds = [...selected];
    const total = domainIds.length;
    let processed = 0;
    let success = 0;
    let failure = 0;
    const failedIds: string[] = [];
    let loadFailed = false;

    const updateProgress = () => {
      progressCallback?.({ total, processed, success, failure });
    };

    bulkLoading = true;
    bulkError = '';

    if (total === 0) {
      updateProgress();
      bulkLoading = false;
      return { success, failure, failedIds };
    }

    try {
      for (let i = 0; i < domainIds.length; i += chunkSize) {
        const chunk = domainIds.slice(i, i + chunkSize);
        try {
          if (action === 'category') {
            await api.bulkCategory(chunk, category ?? '');
          } else {
            await api.bulkDecision(chunk, action);
          }
          success += chunk.length;
        } catch (chunkError) {
          console.error('Failed to apply bulk action chunk', chunkError);
          failure += chunk.length;
          failedIds.push(...chunk);
        } finally {
          processed += chunk.length;
          updateProgress();
        }
      }
      await loadDomains(pagination.page);
    } catch (error) {
      console.error('Failed to refresh domains after bulk action:', error);
      loadFailed = true;
    } finally {
      bulkLoading = false;
    }

    if (failure > 0) {
      selected = [...failedIds];
    } else {
      selected = [];
    }

    const failureMessage = failure > 0 ? 'Some entries failed; they remain selected for retry.' : '';
    const loadMessage = loadFailed ? 'Failed to refresh domains after bulk action.' : '';
    bulkError = [loadMessage, failureMessage].filter(Boolean).join(' ');

    return { success, failure, failedIds };
  }

  async function handleSort(field: DomainSortField) {
    if (sort === field) {
      order = order === 'asc' ? 'desc' : 'asc';
    } else {
      sort = field;
      order = 'asc';
    }

    await updateUrlParams(1);
    await loadDomains(1);
  }

  async function changePage(nextPage: number) {
    await updateUrlParams(nextPage);
    await loadDomains(nextPage);
  }

  async function changeCategories(nextCategories: CategoryFilterValue[]) {
    category = nextCategories;
    await updateUrlParams(1);
    await loadDomains(1);
  }

  async function toggleCategory(value: CategoryFilterValue) {
    if (category.includes(value)) {
      await changeCategories(category.filter(opt => opt !== value));
    } else {
      await changeCategories([...category, value]);
    }
  }

  async function clearCategories() {
    if (category.length === 0) return;
    await changeCategories([]);
  }

  async function setStatus(value: FilterStatus) {
    status = value;
    await updateUrlParams(1);
    await loadDomains(1);
  }

  async function submitSearch() {
    await updateUrlParams(1);
    await loadDomains(1);
  }

  function handleSearchKeydown(event: KeyboardEvent) {
    if (event.key === 'Enter') {
      event.preventDefault();
      submitSearch();
    }
  }

  $effect(() => {
    if (!useFixtureDomains || !initialLoad || domains.length > 0) {
      return;
    }

    domains = [fixtureDomain];
    pagination = { page: 1, limit: 50, total: 1, total_pages: 1 };
  });
</script>

<svelte:head>
  <title>Donut-Hole · Domains</title>
  <meta name="description" content="Review and manage domains classified by Donut-Hole." />
</svelte:head>

<div class="page">
  <div class="header">
    <div class="header-top">
      <h1>Domains</h1>
      <div class="header-actions">
        <button class="ingest-btn" onclick={triggerIngest} disabled={ingesting}>
          {#if ingesting}
            <Loader2 size={16} class="spin" aria-hidden="true" /> Scanning...
          {:else}
            <Radar size={16} aria-hidden="true" /> Scan Pi-hole
          {/if}
        </button>
        <button class="analyze-btn" onclick={triggerAnalyze} disabled={analyzing}>
          {#if analyzing}
            <Loader2 size={16} class="spin" aria-hidden="true" /> Analyzing...
          {:else}
            <BrainCircuit size={16} aria-hidden="true" /> Analyze
          {/if}
        </button>
      </div>
    </div>

    <div class="filters-bar">
      <div class="filter-group" role="group" aria-label="Filter by status">
        <span class="filter-group-label">Status</span>
        <div class="pill-row">
          {#each STATUS_OPTIONS as opt}
            <button
              type="button"
              class="pill"
              class:active={status === opt}
              aria-pressed={status === opt}
              onclick={() => setStatus(opt)}
            >
              {opt === 'ALL' ? 'All' : opt[0] + opt.slice(1).toLowerCase()}
            </button>
          {/each}
        </div>
      </div>

      <div class="filter-group filter-group-full" role="group" aria-label="Filter by category">
        <span class="filter-group-label">Category</span>
        <div class="pill-row">
          <button
            type="button"
            class="pill"
            class:active={category.length === 0}
            aria-pressed={category.length === 0}
            onclick={clearCategories}
          >
            All
          </button>
          {#each CATEGORY_FILTER_OPTIONS as option}
            <button
              type="button"
              class="pill"
              class:active={category.includes(option.value)}
              aria-pressed={category.includes(option.value)}
              onclick={() => toggleCategory(option.value)}
            >
              {option.label}
            </button>
          {/each}
        </div>
      </div>

      <div class="filter-trailing">
        <div class="filter-group">
          <label class="filter-group-label" for="device-filter">Device</label>
          <select
            id="device-filter"
            class="device-select"
            value={device}
            onchange={(e) => {
              device = e.currentTarget.value;
              updateUrlParams(1);
              loadDomains(1);
            }}
            aria-label="Filter by device"
          >
            <option value="">All devices</option>
            {#if device && !devices.includes(device)}
              <option value={device}>{device}</option>
            {/if}
            {#each devices as dev}
              <option value={dev}>{dev}</option>
            {/each}
          </select>
        </div>

        <div class="filter-actions">
          <div class="search-wrapper">
          <input
            id="domain-search"
            class="search-input"
            type="search"
            placeholder="Search domains…"
            bind:value={search}
            aria-label="Search domains"
            onkeydown={handleSearchKeydown}
          />
          <button
            type="button"
            class="search-btn"
            onclick={submitSearch}
            aria-label="Submit search"
            title="Search"
          >
            <Search size={18} />
          </button>
        </div>
        <div class="pagination">
          <button
            disabled={pagination.page <= 1}
            onclick={() => changePage(pagination.page - 1)}
            aria-label="Previous page"
          >
            ‹ Prev
          </button>
          <span>{pagination.page} / {pagination.total_pages}</span>
          <button
            disabled={pagination.page >= pagination.total_pages}
            onclick={() => changePage(pagination.page + 1)}
            aria-label="Next page"
          >
            Next ›
          </button>
          </div>
        </div>
      </div>
    </div>
  </div>
  
  <div class="list-container" class:loading={loading}>
    <DomainList
      {domains}
      {loading}
      {sort}
      {order}
      groupBy={group}
      bind:selected
      onView={handleView}
      onSort={handleSort}
    />
  </div>

  <BulkActionBar 
    selectedCount={selected.length}
    selectedBreakdown={selectedCategoryBreakdown}
    loading={bulkLoading}
    error={bulkError}
    onAction={handleBulkAction}
    onClear={() => selected = []}
  />

  <DomainDetailModal 
    bind:open={modalOpen}
    domain={selectedDomain}
    onClose={handleDetailModalClose}
    onDecide={handleDecide}
    onClassify={handleClassify}
  />
</div>

<style>
  .page {
    padding: 1.5rem;
    padding-bottom: 5rem;
  }

  .header {
    margin-bottom: 1.25rem;
  }

  .header-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 1rem;
  }

  h1 {
    font-size: 1.5rem;
    font-weight: 600;
  }

  .header-actions {
    display: flex;
    gap: 0.5rem;
  }

  /* --- Pill filter bar --- */
  .filters-bar {
    display: flex;
    align-items: flex-start;
    gap: 1.25rem;
    flex-wrap: wrap;
  }

  .filter-group {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
  }

  .filter-group-label {
    font-size: 0.7rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--color-muted);
  }

  .pill-row {
    display: flex;
    gap: 0.25rem;
    flex-wrap: wrap;
  }

  .filter-group-full {
    flex-basis: 100%;
  }

  .device-select {
    height: 2.125rem;
    border-radius: var(--radius-sm);
    border: 1px solid var(--color-border);
    background: var(--color-surface);
    color: var(--color-fg);
    padding: 0 0.65rem;
    font-size: 0.875rem;
    width: fit-content;
    min-width: 12rem;
    max-width: 100%;
  }

  .pill {
    padding: 0.3rem 0.65rem;
    font-size: 0.75rem;
    font-weight: 500;
    border: 1px solid var(--color-border);
    border-radius: 9999px;
    background: var(--color-surface);
    color: var(--color-muted);
    cursor: pointer;
    white-space: nowrap;
    transition: background 150ms ease, color 150ms ease, border-color 150ms ease;
  }

  .pill:hover {
    border-color: var(--color-fg);
    color: var(--color-fg);
  }

  .pill.active {
    background: var(--color-fg);
    color: var(--color-surface);
    border-color: var(--color-fg);
  }

  .pill:focus-visible {
    outline: 2px solid var(--focus-ring);
    outline-offset: 2px;
  }

  /* --- Trailing controls --- */
  .filter-trailing {
    display: flex;
    gap: 0.75rem;
    align-items: flex-end;
    justify-content: space-between;
    flex-basis: 100%;
    flex-wrap: wrap;
  }

  .filter-actions {
    display: flex;
    gap: 0.75rem;
    align-items: center;
    flex-wrap: wrap;
    margin-left: auto;
  }

  .search-input {
    height: 2.125rem;
    border-radius: var(--radius-sm);
    border: 1px solid var(--color-border);
    background: var(--color-surface);
    color: var(--color-fg);
    padding: 0 0.75rem;
    min-width: 13rem;
    font-size: 0.8125rem;
  }

  .search-wrapper {
    display: flex;
    align-items: center;
    gap: 0.25rem;
  }

  .search-wrapper .search-input {
    border-top-right-radius: 0;
    border-bottom-right-radius: 0;
    border-right: none;
    min-width: 10rem;
  }

  .search-btn {
    height: 2.125rem;
    width: 2.125rem;
    border-radius: var(--radius-sm);
    border-top-left-radius: 0;
    border-bottom-left-radius: 0;
    border: 1px solid var(--color-border);
    background: var(--color-surface);
    color: var(--color-fg);
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: background 0.15s ease;
  }

  .search-btn:hover {
    background: var(--color-primary);
    color: white;
  }

  .search-btn:focus-visible {
    outline: 2px solid var(--color-primary);
    outline-offset: 2px;
  }

  /* --- Action buttons --- */
  .ingest-btn,
  .analyze-btn {
    padding: 0.45rem 0.9rem;
    color: white;
    border: none;
    border-radius: 4px;
    cursor: pointer;
    font-weight: 500;
    font-size: 0.8125rem;
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
  }

  .ingest-btn { background: var(--color-primary); }
  .ingest-btn:hover { background: var(--color-primary-strong); }
  .analyze-btn { background: var(--color-info); }
  .analyze-btn:hover { background: var(--color-info-strong); }

  .ingest-btn:disabled,
  .analyze-btn:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  /* Spin animation for loading icons */
  :global(.spin) {
    animation: spin 0.8s linear infinite;
  }

  @keyframes spin {
    to { transform: rotate(360deg); }
  }

  @media (prefers-reduced-motion: reduce) {
    :global(.spin) {
      animation: none;
    }
  }

  /* --- Pagination --- */
  .pagination {
    display: flex;
    gap: 0.5rem;
    align-items: center;
  }

  .pagination button {
    padding: 0.35rem 0.75rem;
    font-size: 0.8125rem;
    border: 1px solid var(--color-border);
    background: var(--color-surface);
    color: var(--color-fg);
    border-radius: 4px;
    cursor: pointer;
  }

  .pagination button:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }

  .pagination span {
    font-size: 0.8rem;
    color: var(--color-muted);
    white-space: nowrap;
  }

  /* --- Table container --- */
  .list-container {
    min-height: 400px;
    position: relative;
  }

  .list-container.loading {
    opacity: 0.6;
    pointer-events: none;
  }

  /* Mobile: stack header, let pills and search scroll */
  @media (max-width: 768px) {
    .header-top {
      flex-direction: column;
      align-items: flex-start;
      gap: 0.75rem;
    }
    .header-actions {
      flex-wrap: wrap;
      width: 100%;
    }
    .header-actions button {
      padding: 0.6rem 0.9rem;
    }
    .filter-trailing {
      width: 100%;
    }
    .search-wrapper {
      flex: 1;
    }
    .search-input {
      flex: 1;
      min-width: 0;
    }
    .search-wrapper {
      min-width: 0;
      width: 100%;
    }
    .filter-group {
      min-width: 0;
      width: 100%;
    }
    .pill-row-scroll {
      max-width: 100%;
    }
    .filters-bar {
      display: grid; /* definite track lets children shrink below their content width */
      grid-template-columns: minmax(0, 1fr);
      gap: 0.75rem;
    }
    .filter-trailing {
      min-width: 0;
      flex-wrap: wrap;
      margin-left: 0;
      width: 100%;
    }
    .filter-actions {
      margin-left: 0;
      width: 100%;
    }
  }

  .device-filter-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.35rem 0.65rem;
    border-radius: 9999px;
    background: var(--bg-tertiary, rgba(59, 130, 246, 0.14));
    border: 1px solid var(--accent-primary, #3b82f6);
    color: var(--text-primary);
    font-size: 0.8125rem;
    white-space: nowrap;
  }

  .device-filter-clear {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: none;
    border: none;
    color: var(--text-secondary);
    cursor: pointer;
    font-size: 1rem;
    line-height: 1;
    padding: 0 0.15rem;
  }

  .device-filter-clear:hover {
    color: var(--text-primary);
  }
</style>
