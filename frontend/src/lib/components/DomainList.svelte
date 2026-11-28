<script lang="ts">
  import { UiTable } from '$wrappers';
  import { api } from '$lib/api/client';
  import {
    groupDomainsByCategory,
    sortDomains,
    type DomainListDomain,
    type DomainSortField
  } from './domain-list-utils';
  import type { FilterGroup, FilterSortOrder } from '$lib/state/filters';

  type Domain = DomainListDomain;

  let {
    domains = $bindable<Domain[]>([]),
    selected = $bindable<string[]>([]),
    loading = false,
    sort = 'created_at' as DomainSortField,
    order = 'desc' as FilterSortOrder,
    groupBy = 'none' as FilterGroup,
    onView,
    onSort
  } = $props<{
    domains?: Domain[];
    selected?: string[];
    loading?: boolean;
    sort?: DomainSortField;
    order?: FilterSortOrder;
    groupBy?: FilterGroup;
    onView?: (id: string) => void;
    onSort?: (field: DomainSortField) => void;
  }>();

  const normalizedSort = $derived((sort === 'created_at' ? 'created_at' : sort) as DomainSortField);
  const sortedDomains = $derived(sortDomains(domains, normalizedSort, order));
  const groupedDomains = $derived(groupBy === 'category' ? groupDomainsByCategory(sortedDomains) : []);
  const rowDomains = $derived(groupBy === 'category' ? groupedDomains.flatMap((group) => group.domains) : sortedDomains);

  const rowButtonRefs = new Map<string, HTMLButtonElement>();

  function setRowButtonRef(id: string, node: HTMLButtonElement | null) {
    if (node) {
      rowButtonRefs.set(id, node);
    } else {
      rowButtonRefs.delete(id);
    }
  }

  function focusAdjacentRow(direction: 'next' | 'prev', currentId: string) {
    const currentIndex = rowDomains.findIndex((d: Domain) => d.id === currentId);
    if (currentIndex === -1) return;
    const nextIndex = direction === 'next' ? currentIndex + 1 : currentIndex - 1;
    if (nextIndex < 0 || nextIndex >= rowDomains.length) return;
    const nextId = rowDomains[nextIndex]?.id;
    const nextButton = nextId ? rowButtonRefs.get(nextId) : null;
    nextButton?.focus();
  }

  function handleRowActionKeydown(event: KeyboardEvent, domainId: string) {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      focusAdjacentRow('next', domainId);
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      focusAdjacentRow('prev', domainId);
    }
  }

  function rowActionButton(node: HTMLButtonElement, domainId: string) {
    setRowButtonRef(domainId, node);
    return {
      destroy() {
        setRowButtonRef(domainId, null);
      }
    };
  }

  function getSortAria(field: DomainSortField) {
    if (sort !== field) {
      return 'none';
    }
    return order === 'asc' ? 'ascending' : 'descending';
  }

  function toggleSelect(id: string) {
    if (selected.includes(id)) {
      selected = selected.filter((s: string) => s !== id);
    } else {
      selected = [...selected, id];
    }
  }

  function toggleAll() {
    if (selected.length === rowDomains.length) {
      selected = [];
    } else {
      selected = rowDomains.map((d: Domain) => d.id);
    }
  }

  function viewDomain(id: string) {
    onView?.(id);
  }

  function requestSort(field: DomainSortField) {
    onSort?.(field);
  }

  function sortIndicator(field: string) {
    if (sort !== field) return ' ';
    return order === 'asc' ? '↑' : '↓';
  }

  const NEW_DOMAIN_WINDOW_MS = 24 * 60 * 60 * 1000;

  function isNewDomain(domain: Domain): boolean {
    const raw = domain.created_at ?? domain.first_seen;
    if (!raw) return false;
    const ts = new Date(raw).getTime();
    return Number.isFinite(ts) && Date.now() - ts <= NEW_DOMAIN_WINDOW_MS;
  }

  function formatFirstSeen(domain: Domain): string {
    const raw = domain.first_seen ?? domain.created_at;
    if (!raw) return '—';
    return new Date(raw).toLocaleDateString();
  }

  function statusLabel(domain: Domain): string {
    if (domain.decision) {
      const a = domain.decision.action;
      return a[0].toUpperCase() + a.slice(1);
    }
    if (domain.classification) return 'Classified';
    return 'Pending';
  }

  function statusClass(domain: Domain): string {
    if (domain.decision) {
      const a = domain.decision.action.toLowerCase();
      if (a === 'block') return 'status-blocked';
      if (a === 'allow' || a === 'approve') return 'status-allowed';
      return 'status-decided';
    }
    if (domain.classification) return 'status-classified';
    return 'status-pending';
  }

  let updatingDomainId = $state<string | null>(null);

  function getToggleButtonText(domain: Domain): string {
    if (!domain.decision || domain.decision.action === 'pending') return 'Block';
    const a = domain.decision.action.toLowerCase();
    if (a === 'block') return 'Blocked';
    if (a === 'allow' || a === 'approve') return 'Allowed';
    return 'Block';
  }

  async function handleRowDecision(domain: Domain) {
    const currentText = getToggleButtonText(domain);
    let action: 'block' | 'allow';

    if (currentText === 'Block') {
      action = 'block';
    } else if (currentText === 'Blocked') {
      action = 'block'; // Toggle off
    } else {
      action = 'allow'; // Toggle off Allowed
    }

    // Store original state for rollback
    const originalDecision = domain.decision ? { ...domain.decision } : undefined;

    // Optimistically update UI
    if (currentText === 'Block') {
      // Adding block decision
      domain.decision = { action };
    } else {
      // Removing decision
      domain.decision = undefined;
    }

    updatingDomainId = domain.id;
    try {
      await api.setDecision(domain.id, action);
      // No need to refresh - we already updated optimistically
    } catch (error) {
      // Revert to original state on error
      domain.decision = originalDecision;
      console.error('Failed to update decision:', error);
    } finally {
      updatingDomainId = null;
    }
  }

  const skeletonRows = Array.from({ length: 4 });

  const COL_COUNT = 7;
</script>

<div class="domain-list" class:loading-state={loading}>
  {#if loading}
    <div class="loading-state-inner" role="status" aria-live="polite">
      <div class="spinner" aria-hidden="true"></div>
      <p class="loading-text">Loading domains…</p>
      <div class="skeleton-table" aria-hidden="true">
        {#each skeletonRows as _}
          <div class="skeleton-row"></div>
        {/each}
      </div>
    </div>
  {:else if domains.length === 0}
    <div class="empty">No domains found</div>
  {:else}
    <UiTable>
      <table class="ui-table" aria-label="Domains table">
      <thead>
        <tr>
          <th scope="col" class="checkbox">
              <input
                type="checkbox"
                checked={selected.length === rowDomains.length && rowDomains.length > 0}
                onchange={toggleAll}
                aria-label="Select all domains"
              />
          </th>
          <th scope="col" aria-sort={getSortAria('name')}>
            <button class="sort-btn" type="button" onclick={() => requestSort('name')} aria-label="Sort by name">
              Domain {sortIndicator('name')}
            </button>
          </th>
          <th scope="col" aria-sort={getSortAria('category')}>
            <button class="sort-btn" type="button" onclick={() => requestSort('category')} aria-label="Sort by category">
              Category {sortIndicator('category')}
            </button>
          </th>
          <th scope="col" aria-sort={getSortAria('confidence')}>
            <button class="sort-btn" type="button" onclick={() => requestSort('confidence')} aria-label="Sort by confidence">
              Confidence {sortIndicator('confidence')}
            </button>
          </th>
          <th scope="col">Status</th>
          <th scope="col" aria-sort={getSortAria('created_at')}>
            <button class="sort-btn" type="button" onclick={() => requestSort('created_at')} aria-label="Sort by first seen">
              First Seen {sortIndicator('created_at')}
            </button>
          </th>
          <th scope="col" class="col-actions">Actions</th>
        </tr>
      </thead>
      <tbody>
        {#if groupBy === 'category'}
          {#each groupedDomains as categoryGroup (categoryGroup.group)}
            <tr class="group-row" aria-label={`Group ${categoryGroup.group}`}>
              <td colspan={COL_COUNT}>
                <span class="group-title">{categoryGroup.group}</span>
                <span class="group-sort-note">Sorted by {sort} ({order})</span>
              </td>
            </tr>
            {#each categoryGroup.domains as domain (domain.id)}
              {@render domainRow(domain)}
            {/each}
          {/each}
        {:else}
          {#each sortedDomains as domain (domain.id)}
            {@render domainRow(domain)}
          {/each}
        {/if}
      </tbody>
      </table>
    </UiTable>
  {/if}
</div>

{#snippet domainRow(domain: Domain)}
  <tr
    class:selected={selected.includes(domain.id)}
    class:new-domain={isNewDomain(domain)}
    aria-selected={selected.includes(domain.id)}
  >
    <td class="checkbox">
      <input
        type="checkbox"
        checked={selected.includes(domain.id)}
        onchange={() => toggleSelect(domain.id)}
        aria-label={`Select domain ${domain.name}`}
      />
    </td>
    <td class="domain-name">
      <div class="domain-name-wrap">
        <button
          type="button"
          class="link"
          onclick={() => viewDomain(domain.id)}
          onkeydown={(event: KeyboardEvent) => handleRowActionKeydown(event, domain.id)}
          use:rowActionButton={domain.id}
          aria-label={`View details for ${domain.name}`}
        >
          {domain.name}
        </button>
        {#if isNewDomain(domain)}
          <span class="new-badge" title="Discovered in the last 24 hours">NEW</span>
        {/if}
      </div>
    </td>
    <td>
      {#if domain.classification}
        <span class="category-badge category-{domain.classification.category.toLowerCase()}">
          {domain.classification.category}
        </span>
      {:else}
        <span class="unknown">Unclassified</span>
      {/if}
    </td>
    <td>
      {#if domain.classification}
        <span class="confidence-cell" title="{domain.classification.confidence}%">
          <span class="confidence-bar-track">
            <span
              class="confidence-bar-fill"
              class:high={domain.classification.confidence >= 80}
              class:medium={domain.classification.confidence >= 50 && domain.classification.confidence < 80}
              class:low={domain.classification.confidence < 50}
              style="width: {domain.classification.confidence}%"
            ></span>
          </span>
          <span class="confidence-pct">{domain.classification.confidence}%</span>
        </span>
      {:else}
        <span class="unknown">—</span>
      {/if}
    </td>
    <td>
      <span class="status-badge {statusClass(domain)}">{statusLabel(domain)}</span>
    </td>
    <td class="first-seen">{formatFirstSeen(domain)}</td>
    <td class="col-actions">
      <button
        class="action-toggle {getToggleButtonText(domain).toLowerCase()}"
        onclick={() => handleRowDecision(domain)}
        disabled={updatingDomainId === domain.id}
        title="{getToggleButtonText(domain) === 'Block' ? 'Click to block' : 'Click to unblock'}"
      >
        {#if updatingDomainId === domain.id}
          <span class="spinner"></span>
        {:else}
          {getToggleButtonText(domain)}
        {/if}
      </button>
    </td>
  </tr>
{/snippet}

<style>
  .domain-list {
    width: 100%;
    overflow-x: auto;
  }

  .ui-table {
    width: 100%;
    border-collapse: collapse;
    background: var(--color-surface);
    color: var(--color-fg);
  }

  th,
  td {
    padding: 0.6rem 0.75rem;
    text-align: left;
    border-bottom: 1px solid var(--color-border);
  }

  th {
    font-weight: 600;
    font-size: 0.8rem;
    background: var(--color-surface-muted);
    color: var(--color-muted);
  }

  .sort-btn {
    border: none;
    background: transparent;
    color: inherit;
    cursor: pointer;
    font: inherit;
    padding: 0;
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    transition: color 200ms ease;
  }

  .checkbox {
    width: 40px;
  }

  .domain-name {
    font-family: monospace;
    font-size: 0.85rem;
  }

  .link {
    background: none;
    border: none;
    color: var(--color-link);
    cursor: pointer;
    padding: 0;
    text-decoration: underline;
    transition: color 200ms ease;
  }

  .link:hover {
    color: var(--color-link-hover);
  }

  tr:hover {
    background: var(--color-row-hover);
  }

  tr.selected {
    background: var(--color-row-selected);
  }

  tr {
    transition: background-color 150ms ease;
  }

  /* --- Category badge --- */
  .category-badge {
    display: inline-block;
    padding: 0.2rem 0.5rem;
    border-radius: 9999px;
    font-size: 0.7rem;
    font-weight: 500;
    color: var(--color-fg);
    background: var(--color-muted-bg);
  }

  /* --- Confidence bar --- */
  .confidence-cell {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
  }

  .confidence-bar-track {
    display: inline-block;
    width: 3rem;
    height: 0.4rem;
    border-radius: 9999px;
    background: var(--color-border);
    overflow: hidden;
  }

  .confidence-bar-fill {
    display: block;
    height: 100%;
    border-radius: 9999px;
    transition: width 300ms ease;
  }

  .confidence-bar-fill.high {
    background: var(--color-success, #22c55e);
  }

  .confidence-bar-fill.medium {
    background: #eab308;
  }

  .confidence-bar-fill.low {
    background: var(--color-danger, #ef4444);
  }

  .confidence-pct {
    font-size: 0.75rem;
    font-weight: 500;
    min-width: 2.5rem;
  }

  /* --- Status badge --- */
  .status-badge {
    display: inline-block;
    padding: 0.2rem 0.5rem;
    border-radius: 4px;
    font-size: 0.7rem;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.02em;
  }

  .status-pending {
    color: var(--color-muted);
    background: transparent;
    border: 1px dashed var(--color-border);
  }

  .status-classified {
    color: #6d28d9;
    background: #ede9fe;
  }

  .status-blocked {
    background: var(--color-danger-bg);
    color: var(--color-danger);
  }

  .status-allowed {
    background: var(--color-success-bg);
    color: var(--color-success);
  }

  .status-decided {
    color: var(--color-fg);
    background: var(--color-muted-bg);
  }

  /* --- First seen --- */
  .first-seen {
    font-size: 0.8rem;
    white-space: nowrap;
    color: var(--color-muted);
  }

  /* --- Actions (deferred) --- */
  .col-actions {
    width: 5rem;
    text-align: center;
  }

  .actions-deferred {
    color: var(--color-muted);
    font-size: 0.8rem;
  }

  /* --- Action toggle button --- */
  .action-toggle {
    padding: 4px 10px;
    border-radius: 4px;
    border: 1px solid var(--color-border);
    background: var(--color-surface);
    cursor: pointer;
    font-size: 11px;
    font-weight: 500;
    transition: all 0.2s ease;
    min-width: 60px;
  }

  .action-toggle.block {
    color: var(--color-danger);
    border-color: var(--color-danger);
  }

  .action-toggle.block:hover:not(:disabled) {
    background: var(--color-danger-bg);
  }

  .action-toggle.blocked {
    background: var(--color-danger);
    color: white;
    border-color: var(--color-danger);
  }

  .action-toggle.allowed {
    background: var(--color-success);
    color: white;
    border-color: var(--color-success);
  }

  .action-toggle:hover:not(:disabled) {
    transform: translateY(-1px);
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
  }

  .action-toggle:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }

  .spinner {
    display: inline-block;
    width: 12px;
    height: 12px;
    border: 2px solid currentColor;
    border-top-color: transparent;
    border-radius: 50%;
    animation: spin 0.6s linear infinite;
  }

  @keyframes spin {
    to { transform: rotate(360deg); }
  }

  .unknown {
    color: var(--color-muted);
  }

  .sort-btn:focus-visible,
  .link:focus-visible,
  .checkbox input:focus-visible {
    outline: 2px solid var(--focus-ring);
    outline-offset: 4px;
  }

  .loading,
  .empty {
    padding: 2rem;
    text-align: center;
    color: var(--color-empty-text);
  }

  .group-row td {
    background: var(--color-surface-muted);
    border-top: 1px solid var(--color-border);
    border-bottom: 1px solid var(--color-border);
  }

  .group-title {
    font-weight: 600;
    color: var(--color-fg);
    margin-right: 0.5rem;
  }

  .group-sort-note {
    color: var(--color-muted);
    font-size: 0.8rem;
  }

  .domain-list.loading-state {
    min-height: 400px;
  }

  .loading-state-inner {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.75rem;
    min-height: 320px;
  }

  .spinner {
    width: 40px;
    height: 40px;
    border: 3px solid var(--color-border);
    border-top-color: var(--color-primary);
    border-radius: 9999px;
    animation: spin 1s linear infinite;
  }

  .loading-text {
    color: var(--color-muted);
    font-weight: 600;
  }

  .skeleton-table {
    width: 100%;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
  }

  .skeleton-row {
    height: 1.25rem;
    border-radius: var(--radius-sm);
    background: var(--color-surface-muted);
    border: 1px solid var(--color-border);
    animation: pulse 1.2s ease-in-out infinite;
  }

  @keyframes spin {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
  }

  @keyframes pulse {
    0% { opacity: 0.65; }
    50% { opacity: 1; }
    100% { opacity: 0.65; }
  }

  @media (prefers-reduced-motion: reduce) {
    .link,
    .sort-btn,
    tr,
    .spinner,
    .skeleton-row,
    .confidence-bar-fill {
      transition: none;
    }

    .spinner,
    .skeleton-row {
      animation: none !important;
    }
  }

  .category-local { background: rgba(20, 184, 166, 0.15); color: #14b8a6; }

  @media (max-width: 768px) {
    .domain-list {
      overflow-x: visible;
    }
    .ui-table, .ui-table tbody, .ui-table tr, .ui-table td {
      display: block;
      width: 100%;
      box-sizing: border-box;
    }
    .ui-table thead {
      display: none;
    }
    .ui-table tbody {
      display: flex;
      flex-direction: column;
      gap: 0.65rem;
    }
    .ui-table tbody tr {
      position: relative;
      padding: 0.75rem 0.85rem;
      padding-left: 2.35rem;
      border: 1px solid var(--color-border);
      border-radius: 8px;
      background: var(--color-surface);
    }
    .ui-table tbody tr.group-row {
      padding-left: 0.85rem;
    }
    .ui-table td {
      padding: 0.2rem 0;
      border: none;
    }
    .ui-table td.checkbox {
      position: absolute;
      top: 0.85rem;
      left: 0.75rem;
      width: auto;
      padding: 0;
    }
    .ui-table td.domain-name {
      padding-right: 5.5rem;
      word-break: break-all;
    }
    .ui-table td.domain-name .link {
      text-align: left;
      font-weight: 600;
      font-size: 0.92rem;
      word-break: break-all;
    }
    .ai-reasoning {
      max-width: 100%;
      font-size: 0.8rem;
      margin-top: 0.3rem;
    }
    .ui-table td:nth-child(3),
    .ui-table td:nth-child(4),
    .ui-table td:nth-child(5),
    .ui-table td.first-seen {
      display: inline-flex;
      align-items: center;
      width: auto;
      margin-right: 0.5rem;
      margin-top: 0.35rem;
      vertical-align: middle;
    }
    .ui-table td.first-seen {
      font-size: 0.75rem;
      color: var(--color-muted);
    }
    .ui-table td.col-actions {
      position: absolute;
      top: 0.7rem;
      right: 0.75rem;
      width: auto;
      padding: 0;
    }
    .action-toggle {
      padding: 0.35rem 0.65rem;
      font-size: 0.78rem;
      min-height: 32px;
    }
  }
  .category-dns-sd { background: rgba(99, 102, 241, 0.15); color: #6366f1; }

  tr.new-domain {
    background: color-mix(in srgb, var(--color-primary, #2563eb) 6%, var(--color-surface));
  }
  tr.new-domain td:first-child {
    box-shadow: inset 3px 0 0 var(--color-primary, #2563eb);
  }
  .domain-name-wrap {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.45rem;
  }
  .new-badge {
    display: inline-flex;
    align-items: center;
    padding: 0.1rem 0.4rem;
    border-radius: 999px;
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    background: rgba(37, 99, 235, 0.15);
    color: var(--color-primary, #2563eb);
    line-height: 1.2;
  }
</style>
