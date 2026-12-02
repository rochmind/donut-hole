<script lang="ts">
  import { Dialog as ArkDialog } from '@ark-ui/svelte/dialog';
  import { Portal } from '@ark-ui/svelte/portal';
  import { fly } from 'svelte/transition';
  import { cubicOut } from 'svelte/easing';
  import { browser } from '$app/environment';
  import { onDestroy, onMount } from 'svelte';
  import { show } from '$lib/utils/toast';

  const CATEGORY_OPTIONS = [
    'Legitimate',
    'Trackers',
    'Ads',
    'Local',
    'DNS-SD',
    'Malicious',
    'Phishing',
    'Ambiguous'
  ];

  type BulkAction = 'block' | 'allow' | 'category';
  type BulkProgressState = {
    total: number;
    processed: number;
    success: number;
    failure: number;
  };

  type BulkActionSummary = {
    success: number;
    failure: number;
    failedIds: string[];
    message?: string;
  };

  const {
    selectedCount = 0,
    selectedBreakdown = [],
    loading = false,
    error = '',
    onAction,
    onClear
  } = $props<{
    selectedCount?: number;
    selectedBreakdown?: { category: string; count: number }[];
    loading?: boolean;
    error?: string;
    onAction?: (
      action: BulkAction,
      progress?: (state: BulkProgressState) => void,
      category?: string
    ) => Promise<BulkActionSummary | void>;
    onClear?: () => void;
  }>();

  let confirmOpen = $state(false);
  let pendingAction = $state<BulkAction | null>(null);
  let selectedCategory = $state(CATEGORY_OPTIONS[0]);
  let progressState = $state<BulkProgressState | null>(null);
  let progressClearTimer: number | null = null;
  const progressPercent = $derived(
    progressState && progressState.total
      ? Math.min(100, Math.round((progressState.processed / progressState.total) * 100))
      : 0
  );

  let prefersReducedMotion = $state(false);
  let reducedMotionQuery: MediaQueryList | null = null;
  let reducedMotionListener: ((event: MediaQueryListEvent) => void) | null = null;
  const flyParams = { y: 40, duration: 200, easing: cubicOut };

  function openConfirm(action: BulkAction) {
    pendingAction = action;
    confirmOpen = true;
    if (progressClearTimer && typeof window !== 'undefined') {
      clearTimeout(progressClearTimer);
      progressClearTimer = null;
    }
  }

  async function confirmAction() {
    const action = pendingAction;
    if (!action) return;
    progressState = { total: selectedCount, processed: 0, success: 0, failure: 0 };
    if (progressClearTimer && typeof window !== 'undefined') {
      clearTimeout(progressClearTimer);
      progressClearTimer = null;
    }
    try {
      const result = await onAction?.(
        action,
        updateProgress,
        action === 'category' ? selectedCategory : undefined
      );
      if (result) {
        const failureNote = result.failure ? ' Failed entries remain selected for retry.' : '';
        const summaryMessage = result.message ??
          `Bulk ${action} completed: ${result.success} succeeded, ${result.failure} failed.`;
        show(summaryMessage + failureNote, result.failure ? 'error' : 'success');
      }
    } finally {
      closeConfirm();
      if (typeof window !== 'undefined') {
        progressClearTimer = window.setTimeout(() => {
          progressState = null;
          progressClearTimer = null;
        }, 400);
      } else {
        progressState = null;
      }
    }
  }

  function updateProgress(state: BulkProgressState) {
    progressState = { ...state };
  }

  function closeConfirm() {
    confirmOpen = false;
    pendingAction = null;
  }

  function clearSelection() {
    onClear?.();
  }

  const actionLabel = $derived(
    pendingAction === null
      ? ''
      : pendingAction === 'block'
      ? 'block'
      : pendingAction === 'allow'
      ? 'allow'
      : `set category to "${selectedCategory}" for`
  );

  $effect(() => {
    if (selectedCount === 0) {
      closeConfirm();
    }
  });

  onMount(() => {
    if (!browser) return;
    reducedMotionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    prefersReducedMotion = reducedMotionQuery.matches;
    reducedMotionListener = (event: MediaQueryListEvent) => {
      prefersReducedMotion = event.matches;
    };
    reducedMotionQuery.addEventListener('change', reducedMotionListener);
  });

  onDestroy(() => {
    if (reducedMotionQuery && reducedMotionListener) {
      reducedMotionQuery.removeEventListener('change', reducedMotionListener);
    }
  });
</script>

{#if selectedCount > 0}
  <div
    class="bulk-action-bar"
    aria-label="Bulk action bar"
    transition:fly={!prefersReducedMotion ? flyParams : undefined}
  >
    <span class="count">{selectedCount} selected</span>
      <div class="actions">
        <button type="button" class="btn btn-danger" onclick={() => openConfirm('block')} disabled={loading}>Block All</button>
        <button type="button" class="btn btn-success" onclick={() => openConfirm('allow')} disabled={loading}>Allow All</button>
        <select bind:value={selectedCategory} aria-label="Bulk category" disabled={loading}>
          {#each CATEGORY_OPTIONS as cat}
            <option value={cat}>{cat}</option>
          {/each}
        </select>
        <button type="button" class="btn btn-secondary" onclick={() => openConfirm('category')} disabled={loading}>Set Category</button>
        <button type="button" class="btn btn-secondary" onclick={clearSelection} disabled={loading}>Clear</button>
    </div>
    {#if error}
      <p class="error" role="alert">{error}</p>
    {/if}
  </div>

    {#if pendingAction}
      <ArkDialog.Root bind:open={confirmOpen} onOpenChange={(event) => { if (!event.open) closeConfirm(); }}>
        <Portal>
          <ArkDialog.Backdrop />
          <ArkDialog.Positioner>
            <ArkDialog.Content aria-label="Bulk action confirmation dialog">
              <ArkDialog.Title>Confirm bulk action</ArkDialog.Title>
              <ArkDialog.Description>
                Are you sure you want to {actionLabel} {selectedCount} selected domains?
              </ArkDialog.Description>
              <div class="breakdown" data-testid="bulk-breakdown">
                <div class="breakdown-header">
                  <span>Category breakdown</span>
                  <span data-testid="bulk-total">{selectedCount} total</span>
                </div>
                {#if selectedBreakdown.length > 0}
                  <ul>
                    {#each selectedBreakdown as entry}
                      <li>
                        <span>{entry.category}</span>
                        <span>{entry.count}</span>
                      </li>
                    {/each}
                  </ul>
                {:else}
                  <p class="breakdown-empty">No classifications available</p>
                {/if}
              </div>
              <div class="confirm-actions">
                <button type="button" class="btn btn-secondary" onclick={closeConfirm} disabled={loading}>Cancel</button>
                <button type="button" class="btn btn-danger" onclick={confirmAction} disabled={loading}>
                  {loading ? 'Applying...' : 'Confirm'}
                </button>
              </div>
            </ArkDialog.Content>
        </ArkDialog.Positioner>
      </Portal>
    </ArkDialog.Root>
  {/if}

  {#if progressState}
    <div class="bulk-progress" data-testid="bulk-progress" role="status" aria-live="polite">
      <span>Processing {progressState.processed} of {progressState.total} selected</span>
      <div
        class="progress-track"
        role="progressbar"
        aria-valuemin="0"
        aria-valuemax={progressState.total || 1}
        aria-valuenow={progressState.processed}
      >
        <span class="progress-value" style={`width: ${progressPercent}%`}></span>
      </div>
      <span class="progress-details">{progressState.success} succeeded · {progressState.failure} failed</span>
    </div>
  {/if}
{/if}

<style>
  .bulk-action-bar {
    position: fixed;
    bottom: 0;
    left: 0;
    right: 0;
    background: var(--color-surface);
    border-top: 1px solid var(--color-border);
    padding: 1rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    box-shadow: var(--color-elevated-shadow);
    z-index: 50;
  }

  .count {
    font-weight: 600;
    color: var(--color-fg);
  }

  .actions {
    display: flex;
    gap: 0.5rem;
  }

  .btn {
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    padding: 0.5rem 0.875rem;
    font-weight: 600;
    cursor: pointer;
  }

  .btn-danger {
    background: var(--color-danger-bg);
    color: var(--color-danger);
    border-color: var(--color-danger-border);
  }

  .btn-success {
    background: var(--color-success-bg);
    color: var(--color-success);
    border-color: var(--color-success-border);
  }

  .btn-secondary {
    background: var(--color-surface);
    color: var(--color-fg);
  }

  .error {
    margin-left: auto;
    color: var(--color-danger);
    font-size: 0.875rem;
  }

  .breakdown {
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface-muted);
    padding: 0.75rem;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
  }

  .breakdown-header {
    display: flex;
    justify-content: space-between;
    font-weight: 600;
    color: var(--color-muted);
  }

  .breakdown ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
  }

  .breakdown li {
    display: flex;
    justify-content: space-between;
    font-size: 0.9rem;
    color: var(--color-fg-muted, var(--color-muted));
  }

  .breakdown-empty {
    font-size: 0.85rem;
    color: var(--color-muted);
    margin: 0;
  }

  :global([data-scope='dialog'][data-part='backdrop']) {
    position: fixed;
    inset: 0;
    background: rgb(0 0 0 / 0.45);
  }

  :global([data-scope='dialog'][data-part='positioner']) {
    position: fixed;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 1rem;
  }

  :global([data-scope='dialog'][data-part='content']) {
    width: min(50vw, 100%);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-lg);
    background: var(--color-surface);
    color: var(--color-fg);
    padding: 1rem;
    display: grid;
    gap: 0.75rem;
  }

  .confirm-actions {
    display: flex;
    justify-content: flex-end;
    gap: 0.5rem;
  }

  .bulk-progress {
    margin-top: 0.5rem;
    padding: 0.75rem;
    border-radius: var(--radius-md);
    border: 1px solid var(--color-border);
    background: var(--color-surface-alt, var(--color-surface-muted));
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    font-size: 0.85rem;
  }

  .progress-track {
    background: var(--color-border);
    border-radius: var(--radius-full, 999px);
    height: 0.35rem;
    overflow: hidden;
  }

  .progress-value {
    display: block;
    height: 100%;
    background: linear-gradient(90deg, var(--color-primary), var(--color-success));
    transform-origin: left;
    transition: width 200ms ease;
  }

  .progress-details {
    font-weight: 600;
    color: var(--color-fg-muted, var(--color-muted));
  }

  .btn:focus-visible,
  :global([data-scope='dialog'] .btn):focus-visible {
    outline: 2px solid var(--color-primary, #3b82f6);
    outline-offset: 3px;
  }

  @media (prefers-reduced-motion: reduce) {
    .bulk-action-bar,
    .progress-track,
    .progress-value,
    .btn {
      transition: none !important;
    }

    .progress-value {
      animation: none !important;
    }
  }
</style>
