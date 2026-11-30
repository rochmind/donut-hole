<script lang="ts">
import { Dialog as ArkDialog } from '@ark-ui/svelte/dialog';
import { Portal } from '@ark-ui/svelte/portal';
import { browser } from '$app/environment';
import { api } from '$lib/api/client';
import { slide } from 'svelte/transition';
import QueryTimelineChart from './QueryTimelineChart.svelte';

type AccordionKey = 'cost' | 'similar' | 'devices' | 'timeline';

let activeSection = $state<AccordionKey | null>(null);

function toggleSection(key: AccordionKey) {
  activeSection = activeSection === key ? null : key;
}

function isSectionOpen(key: AccordionKey) {
  return activeSection === key;
}

  type Classification = {
    category: string;
    confidence: number;
    reasoning: string;
    llm_provider: string;
    llm_model: string;
  };

  type Decision = {
    action: string;
    decided_at: string;
  };

type Domain = {
  id: string;
  name: string;
  root_domain: string;
  query_count: number;
  first_seen: string;
  last_seen: string;
  classification?: Classification;
  decision?: Decision;
  similar_domains?: SimilarDomain[];
  device_queries?: DeviceActivity[];
  query_timelines?: QueryTimelinePoint[];
};

type SimilarDomain = {
  domain: string;
  category?: string;
  confidence?: number;
  score?: number;
};

type DeviceActivity = {
  device_name: string;
  query_count: number;
  first_seen: string;
  last_seen: string;
};

type QueryTimelinePoint = {
  period_start: string;
  period_type: string;
  query_count: number;
};

type DomainDetail = Domain & {
  similar_domains?: SimilarDomain[];
  device_queries?: DeviceActivity[];
  query_timelines?: QueryTimelinePoint[];
};

let {
  open = $bindable(false),
  domain = null,
  onClose,
  onClassify,
  onDecide
} = $props<{
  open?: boolean;
  domain?: Domain | null;
  onClose?: () => void;
  onClassify?: (id: string | undefined) => void;
  onDecide?: (payload: { id: string | undefined; action: string }) => void;
}>();

  function getTitleId(currentDomain?: Domain | null) {
    return currentDomain ? `domain-detail-title-${currentDomain.id}` : 'domain-detail-title';
  }

  function getDescriptionId(currentDomain?: Domain | null) {
    return currentDomain ? `domain-detail-description-${currentDomain.id}` : 'domain-detail-description';
  }

let previousOpen = open;
$effect(() => {
  if (!open && previousOpen) {
    onClose?.();
  }
  previousOpen = open;
});

let detail = $state<DomainDetail | null>(null);
let detailLoading = $state(false);
let detailError = $state('');
let detailVersion = 0;
let domainCostSummary: { total_cost: number; by_provider: any[]; by_model: any[] } | null =
  $state(null);
let costLoading = $state(false);
let costError = $state('');

$effect(() => {
  if (!browser) {
    detail = null;
    detailLoading = false;
    detailError = '';
    detailVersion += 1;
    } else if (!open || !domain?.id) {
      detail = null;
      detailLoading = false;
      detailError = '';
      detailVersion += 1;
      domainCostSummary = null;
      costLoading = false;
      costError = '';
      activeSection = null;
    } else {
      const requestId = ++detailVersion;
      detailLoading = true;
      detailError = '';
      detail = null;
      domainCostSummary = null;
      costLoading = true;
      costError = '';

      (async () => {
        try {
          const data = (await api.getDomain(domain.id)) as DomainDetail;
          if (detailVersion === requestId) {
            detail = data;
          }
        } catch (error) {
          if (detailVersion === requestId) {
            console.error('Failed to load domain detail', error);
            detailError = 'Unable to load enriched insights right now.';
          }
        } finally {
          if (detailVersion === requestId) {
            detailLoading = false;
          }
        }
      })();

      (async () => {
        try {
          const history = await api.getCostHistory({ domainId: domain.id });
          if (detailVersion === requestId) {
            domainCostSummary = aggregateDomainCosts(history);
          }
        } catch (error) {
          if (detailVersion === requestId) {
            console.error('Failed to load cost summary', error);
            costError = 'Unable to load cost data right now.';
          }
        } finally {
          if (detailVersion === requestId) {
            costLoading = false;
          }
        }
      })();
    }
  });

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

let updatingCategory = $state(false);

async function handleCategoryChange(event: Event) {
  const selectEl = event.currentTarget as HTMLSelectElement;
  const newCategory = selectEl.value;
  if (!domain?.id || !newCategory || newCategory === domain.classification?.category) {
    return;
  }
  updatingCategory = true;
  try {
    const updated = await api.updateClassification(domain.id, newCategory);
    domain.classification = {
      ...(domain.classification ?? {}),
      ...updated
    };
    if (detail) {
      detail = await api.getDomain(domain.id);
    }
  } catch (error) {
    console.error('Failed to update category:', error);
  } finally {
    updatingCategory = false;
  }
}

function handleClassify() {
    onClassify?.(domain?.id);
  }

function handleDecide(action: string) {
  open = false;
  onDecide?.({ id: domain?.id, action });
}

function getTimelineChartData() {
  return (detail?.query_timelines ?? [])
    .map((point: QueryTimelinePoint) => ({
      timestamp: point.period_start,
      count: point.query_count
    }))
    .sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime());
}

function hasTimelineData() {
  return (detail?.query_timelines?.length ?? 0) > 0;
}

function hasCostData() {
  return (domainCostSummary?.total_cost ?? 0) > 0;
}

function hasSimilarData() {
  return (detail?.similar_domains?.length ?? 0) > 0;
}

function hasDeviceData() {
  return (detail?.device_queries?.length ?? 0) > 0;
}

function formatDecisionDate(value: string | undefined) {
  if (!value) {
    return null;
  }

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return null;
  }

  return date.toLocaleString();
}

function formatDateLabel(value: string | undefined) {
  if (!value) {
    return 'Unknown';
  }

  return new Date(value).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  });
}

function formatCurrency(value: number | undefined) {
  if (value === undefined) {
    return '$0.00';
  }
  return `$${value.toFixed(2)}`;
}

function aggregateDomainCosts(history: any) {
  const providerMap = new Map<string, { provider: string; cost: number; tokens: number }>();
  const modelMap = new Map<string, { provider: string; model: string; cost: number; tokens: number }>();
  let total = 0;

  for (const entry of history?.items ?? []) {
    total += entry.total_cost ?? 0;
    for (const provider of entry.by_provider ?? []) {
      const existing = providerMap.get(provider.provider) ?? {
        provider: provider.provider,
        cost: 0,
        tokens: 0
      };
      existing.cost += provider.cost ?? 0;
      existing.tokens += provider.tokens ?? 0;
      providerMap.set(provider.provider, existing);
    }
    for (const model of entry.by_model ?? []) {
      const key = `${model.provider}-${model.model}`;
      const existing = modelMap.get(key) ?? {
        provider: model.provider,
        model: model.model,
        cost: 0,
        tokens: 0
      };
      existing.cost += model.cost ?? 0;
      existing.tokens += model.tokens ?? 0;
      modelMap.set(key, existing);
    }
  }

  return {
    total_cost: total,
    by_provider: Array.from(providerMap.values()).sort((a, b) => b.cost - a.cost),
    by_model: Array.from(modelMap.values()).sort((a, b) => b.cost - a.cost)
  };
}
</script>

<ArkDialog.Root bind:open>
  <Portal>
    {#if domain && open}
      <ArkDialog.Backdrop class="domain-detail-backdrop" />
      <ArkDialog.Positioner class="domain-detail-positioner">
        <ArkDialog.Content
          class="domain-detail-dialog"
          data-testid="domain-detail-modal"
          aria-modal="true"
          aria-labelledby={getTitleId(domain)}
          aria-describedby={getDescriptionId(domain)}
        >
          <header>
            <ArkDialog.Title id={getTitleId(domain)}>{domain.name}</ArkDialog.Title>
            <ArkDialog.CloseTrigger
              class="close"
              aria-label="Close domain detail dialog"
            >
              <span aria-hidden="true">&times;</span>
            </ArkDialog.CloseTrigger>
          </header>

          <div class="content">
            <div class="fixed-details">
            <section id={getDescriptionId(domain)}>
              <h3>Domain Info</h3>
              <dl>
                <dt>Root Domain</dt>
                <dd>{domain.root_domain}</dd>
                <dt>Query Count</dt>
                <dd>{domain.query_count}</dd>
                <dt>First Seen</dt>
                <dd>{new Date(domain.first_seen).toLocaleDateString()}</dd>
                <dt>Last Seen</dt>
                <dd>{new Date(domain.last_seen).toLocaleDateString()}</dd>
              </dl>
            </section>

            <section>
              <h3>Classification</h3>
              {#if domain.classification}
                <dl>
                  <dt>Category</dt>
                  <dd class="category-edit-row">
                    <span class={`category-badge category-${domain.classification.category.toLowerCase()}`}>
                      {domain.classification.category}
                    </span>
                    <select
                      class="category-select"
                      aria-label="Change classification category"
                      value={domain.classification.category}
                      disabled={updatingCategory}
                      onchange={handleCategoryChange}
                    >
                      {#each CATEGORY_OPTIONS as cat}
                        <option value={cat}>{cat}</option>
                      {/each}
                    </select>
                  </dd>
                  <dt>Confidence</dt>
                  <dd>
                    <span class:high={domain.classification.confidence >= 80} class="confidence">
                      {domain.classification.confidence}%
                    </span>
                  </dd>
                  <dt>Reasoning</dt>
                  <dd>{domain.classification.reasoning}</dd>
                  <dt>Model</dt>
                  <dd>{domain.classification.llm_provider} / {domain.classification.llm_model}</dd>
                </dl>
              {:else}
                <p>Not classified yet.</p>
                <button type="button" class="btn btn-primary" onclick={handleClassify}>
                  Classify Now
                </button>
              {/if}
            </section>

            <section>
              <h3>Decision</h3>
              {#if domain.decision}
                {@const decidedAt = formatDecisionDate(domain.decision.decided_at)}
                <dl>
                  <dt>Action</dt>
                  <dd>
                    <span class={`decision decision-${domain.decision.action}`}>
                      {domain.decision.action}
                    </span>
                  </dd>
                  {#if decidedAt}
                    <dt>Decided At</dt>
                    <dd>{decidedAt}</dd>
                  {/if}
                </dl>
              {:else}
                <p>No decision yet.</p>
              {/if}

              <div class="actions">
                <button type="button" class="btn btn-danger" onclick={() => handleDecide('block')}>
                  Block
                </button>
                <button type="button" class="btn btn-success" onclick={() => handleDecide('approve')}>
                  Approve
                </button>
                <button type="button" class="btn btn-secondary" onclick={() => handleDecide('skip')}>
                  Skip
                </button>
              </div>
            </section>
            </div>

            <div class="accordion-scroll-area">
              {#if hasCostData()}
                <section class="accordion-section">
                  <button
                    type="button"
                    class="accordion-trigger"
                    aria-expanded={isSectionOpen('cost')}
                    aria-controls="accordion-cost"
                    onclick={() => toggleSection('cost')}
                  >
                    <span class="accordion-title">Cost summary</span>
                    <span class="accordion-icon" class:expanded={isSectionOpen('cost')}>&#x25B8;</span>
                  </button>
                  {#if isSectionOpen('cost')}
                    <div id="accordion-cost" class="accordion-panel" role="region" transition:slide={{ duration: 200 }}>
                      <dl>
                        <dt>Total spend</dt>
                        <dd>{formatCurrency(domainCostSummary?.total_cost)}</dd>
                      </dl>
                      <div class="cost-breakdowns">
                        <div>
                          <h4>By provider</h4>
                          <ul>
                            {#each domainCostSummary?.by_provider ?? [] as entry}
                              <li>{entry.provider} · {formatCurrency(entry.cost)}</li>
                            {/each}
                          </ul>
                        </div>
                        <div>
                          <h4>By model</h4>
                          <ul>
                            {#each domainCostSummary?.by_model ?? [] as entry}
                              <li>{entry.provider} / {entry.model} · {formatCurrency(entry.cost)}</li>
                            {/each}
                          </ul>
                        </div>
                      </div>
                      <a class="cost-link" href="/costs">View full cost dashboard</a>
                    </div>
                  {/if}
                </section>
              {/if}

              {#if detailError}
                <p class="section-error" role="status" aria-live="assertive">{detailError}</p>
              {/if}

              <div class="enriched-wrapper">
              {#if hasSimilarData()}
                <section
                  class="enriched-section enriched-section-similar accordion-section"
                  data-testid="similar-domains-section"
                  aria-live="polite"
                  aria-atomic="true"
                >
                  <button
                    type="button"
                    class="accordion-trigger"
                    aria-expanded={isSectionOpen('similar')}
                    aria-controls="accordion-similar"
                    onclick={() => toggleSection('similar')}
                  >
                    <span class="accordion-title">Similar domains <span class="accordion-count">({detail?.similar_domains?.length ?? 0})</span></span>
                    <span class="accordion-icon" class:expanded={isSectionOpen('similar')}>&#x25B8;</span>
                  </button>

                  {#if isSectionOpen('similar')}
                    <div id="accordion-similar" class="accordion-panel" role="region" transition:slide={{ duration: 200 }}>
                      <ul class="similar-list" data-testid="similar-domains-list">
                        {#each detail?.similar_domains ?? [] as similar (similar.domain)}
                          <li class="similar-item">
                            <span class="similar-name">{similar.domain}</span>
                            <span class="similar-meta">{similar.category ?? 'Uncategorized'} · {similar.confidence ?? '—'}% confidence</span>
                            <span class="similar-score">
                              {similar.score !== undefined ? `${similar.score}% similarity` : 'Similarity unknown'}
                            </span>
                          </li>
                        {/each}
                      </ul>
                    </div>
                  {/if}
                </section>
              {/if}

              {#if hasDeviceData()}
                <section
                  class="enriched-section enriched-section-devices accordion-section"
                  data-testid="device-activity-section"
                  aria-live="polite"
                  aria-atomic="true"
                >
                  <button
                    type="button"
                    class="accordion-trigger"
                    aria-expanded={isSectionOpen('devices')}
                    aria-controls="accordion-devices"
                    onclick={() => toggleSection('devices')}
                  >
                    <span class="accordion-title">Device activity <span class="accordion-count">({detail?.device_queries?.length ?? 0})</span></span>
                    <span class="accordion-icon" class:expanded={isSectionOpen('devices')}>&#x25B8;</span>
                  </button>

                  {#if isSectionOpen('devices')}
                    <div id="accordion-devices" class="accordion-panel" role="region" transition:slide={{ duration: 200 }}>
                      <div class="device-grid" data-testid="device-activity-list">
                        {#each detail?.device_queries ?? [] as device (device.device_name)}
                          <article class="device-card">
                            <p class="device-name">{device.device_name}</p>
                            <p class="device-count">{device.query_count} queries</p>
                            <p class="device-dates">
                              First seen {formatDateLabel(device.first_seen)} · Last seen {formatDateLabel(device.last_seen)}
                            </p>
                          </article>
                        {/each}
                      </div>
                    </div>
                  {/if}
                </section>
              {/if}

              {#if hasTimelineData()}
                <section
                  class="enriched-section enriched-section-timeline accordion-section"
                  data-testid="query-timeline-section"
                  aria-live="polite"
                  aria-atomic="true"
                >
                  <button
                    type="button"
                    class="accordion-trigger"
                    aria-expanded={isSectionOpen('timeline')}
                    aria-controls="accordion-timeline"
                    onclick={() => toggleSection('timeline')}
                  >
                    <span class="accordion-title">Query timeline</span>
                    <span class="accordion-icon" class:expanded={isSectionOpen('timeline')}>&#x25B8;</span>
                  </button>

                  {#if isSectionOpen('timeline')}
                    <div id="accordion-timeline" class="accordion-panel" role="region" transition:slide={{ duration: 200 }}>
                      <QueryTimelineChart data={getTimelineChartData()} />
                    </div>
                  {/if}
                </section>
              {/if}
            </div>
            </div>
          </div>

        </ArkDialog.Content>
      </ArkDialog.Positioner>
    {/if}
  </Portal>
</ArkDialog.Root>

<style>
  :global([data-scope='dialog'][data-part='backdrop'].domain-detail-backdrop) {
    position: fixed;
    inset: 0;
    background: var(--color-backdrop);
    backdrop-filter: blur(3px);
    z-index: 100;
  }

  :global([data-scope='dialog'][data-part='positioner'].domain-detail-positioner) {
    position: fixed;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 1rem 1.5rem;
    overflow: hidden;
    overscroll-behavior: contain;
    z-index: 110;
  }

  :global([data-scope='dialog'][data-part='content'].domain-detail-dialog) {
    width: min(1200px, 96vw);
    inline-size: min(1200px, 96vw);
    max-width: min(1200px, 96vw);
    height: min(82vh, 820px);
    max-height: min(82vh, 820px);
    margin: auto 0;
    background: var(--color-surface);
    border-radius: var(--radius-lg);
    border: 1px solid var(--color-border);
    box-shadow: var(--color-elevated-shadow);
    overflow: hidden;
    display: flex;
    flex-direction: column;
    transform-origin: center;
    opacity: 0;
    transform: scale(0.975);
    transition: opacity 200ms cubic-bezier(0.4, 0, 0.2, 1), transform 200ms cubic-bezier(0.4, 0, 0.2, 1);
  }

  :global([data-scope='dialog'][data-part='content'].domain-detail-dialog[data-state='open']) {
    opacity: 1;
    transform: scale(1);
  }

  :global([data-scope='dialog'][data-part='content'].domain-detail-dialog[data-state='closed']) {
    opacity: 0;
    transform: scale(0.975);
  }

  :global([data-scope='dialog'][data-part='backdrop'].domain-detail-backdrop) {
    transition: opacity 200ms ease;
  }

  :global([data-scope='dialog'][data-part='backdrop'].domain-detail-backdrop[data-state='open']) {
    opacity: 1;
  }

  :global([data-scope='dialog'][data-part='backdrop'].domain-detail-backdrop[data-state='closed']) {
    opacity: 0;
  }

  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 1.25rem 1.75rem;
    border-bottom: 1px solid var(--color-border);
    background: var(--color-surface);
  }

  :global([data-scope='dialog'][data-part='title']) {
    font-size: 1.25rem;
    font-weight: 700;
    font-family: 'Space Grotesk', 'Inter', sans-serif;
    line-height: 1.2;
    color: var(--color-fg);
  }

  .close {
    width: 2rem;
    height: 2rem;
    border: none;
    border-radius: 9999px;
    background: transparent;
    color: var(--color-muted);
    font-size: 1.35rem;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    transition: color 150ms ease, background 150ms ease;
  }

  .close:hover {
    background: var(--color-border);
    color: var(--color-fg);
  }

  .close:focus-visible,
  .btn:focus-visible {
    outline: 2px solid var(--focus-ring);
    outline-offset: 2px;
  }

  .content {
    padding: 1.15rem 1.75rem;
    display: flex;
    flex-direction: column;
    gap: 0.9rem;
    flex: 1;
    min-height: 0;
    overflow: hidden;
    scrollbar-gutter: stable;
  }

  .fixed-details {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.85rem 1.5rem;
    flex: 0 0 auto;
  }

  .fixed-details > section:last-child {
    grid-column: 1 / -1;
    flex-direction: row;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    padding-top: 0.5rem;
    border-top: 1px solid var(--color-border);
  }

  .fixed-details > section:last-child > h3 {
    width: 100%;
  }

  .accordion-scroll-area {
    border-top: 1px solid var(--color-border);
    padding-top: 0.75rem;
    overflow-y: auto;
    overflow-x: hidden;
    overscroll-behavior: contain;
    flex: 1;
    min-height: 180px;
    scrollbar-gutter: stable;
  }

  section {
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
  }

  h3 {
    margin: 0;
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: var(--color-muted);
  }

  dl {
    display: grid;
    grid-template-columns: 115px 1fr;
    gap: 0.35rem 0.5rem;
    margin: 0;
  }

  dt {
    font-size: 0.85rem;
    color: var(--color-muted);
    font-weight: 600;
  }

  dd {
    margin: 0;
    font-size: 0.9rem;
    color: var(--color-fg);
    overflow-wrap: anywhere;
  }

  .category-edit-row {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.5rem;
  }

  .category-select {
    padding: 0.2rem 0.5rem;
    font-size: 0.8rem;
    border-radius: var(--radius-sm);
    border: 1px solid var(--color-border);
    background: var(--color-surface);
    color: var(--color-fg);
    cursor: pointer;
  }

  .category-select:disabled {
    opacity: 0.6;
    cursor: wait;
  }

  .category-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 0.25rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--color-fg);
    background: var(--color-muted-bg);
  }

  .confidence {
    font-weight: 600;
  }

  .confidence.high {
    color: var(--color-success);
  }

  .decision {
    border-radius: 9999px;
    padding: 0.2rem 0.7rem;
    font-size: 0.8rem;
    font-weight: 600;
  }

  .decision-block {
    background: var(--color-danger-soft);
    color: var(--color-danger);
  }

  .decision-approve {
    background: var(--color-success-soft);
    color: var(--color-success);
  }

  .actions {
    display: flex;
    gap: 0.75rem;
    margin-top: 0.75rem;
  }

  .btn {
    border: none;
    border-radius: 0.5rem;
    padding: 0.5rem 1rem;
    font-weight: 600;
    cursor: pointer;
    font-size: 0.85rem;
    transition: opacity 150ms ease;
  }

  .btn:hover {
    opacity: 0.85;
  }

  .btn-primary {
    background: var(--color-primary);
    color: var(--color-on-primary);
  }

  .btn-danger {
    background: var(--color-danger);
    color: var(--color-on-danger);
  }

  .btn-success {
    background: var(--color-success);
    color: var(--color-on-success);
  }

  .btn-secondary {
    background: var(--color-muted);
    color: var(--color-on-secondary);
  }

  .section-error {
    margin: 0;
    padding: 0.75rem 1rem;
    border-radius: var(--radius-md);
    background: var(--color-danger-soft);
    color: var(--color-danger);
    font-size: 0.9rem;
    font-weight: 600;
  }

  .enriched-wrapper {
    display: flex;
    flex-direction: column;
    gap: 0;
  }

  .enriched-section {
    padding: 0;
    border-radius: 0;
    border: none;
    background: transparent;
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }

  .cost-breakdowns {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 1rem;
  }

  .cost-breakdowns h4 {
    margin: 0 0 0.25rem;
    font-size: 0.75rem;
    font-weight: 600;
    color: var(--color-muted);
  }

  .cost-breakdowns ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
    font-size: 0.9rem;
    color: var(--color-fg);
  }

  .cost-link {
    font-size: 0.85rem;
    color: var(--color-primary);
    text-decoration: none;
    font-weight: 600;
  }

  .accordion-title {
    margin: 0;
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--color-muted);
    text-transform: uppercase;
    letter-spacing: 0.04em;
    line-height: 1;
    flex-shrink: 0;
  }

  .section-state {
    margin: 0;
    color: var(--color-muted);
    font-style: italic;
  }

  .similar-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.65rem;
  }

  .similar-item {
    display: flex;
    flex-direction: column;
    padding: 0.75rem;
    border-radius: var(--radius-sm);
    border: 1px solid var(--color-border);
    background: var(--color-surface-muted);
    gap: 0.25rem;
  }

  .enriched-wrapper {
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }

  .enriched-wrapper .accordion-section {
    padding: 0.25rem 0.75rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    background: var(--color-surface);
  }

  .enriched-wrapper .accordion-panel {
    padding-bottom: 0.75rem;
  }

  .accordion-count {
    font-weight: 500;
    color: var(--color-muted);
    font-size: 0.85em;
  }

  .similar-name {
    font-weight: 600;
    color: var(--color-fg);
    overflow-wrap: anywhere;
    word-break: break-word;
  }

  .similar-meta {
    font-size: 0.8rem;
    color: var(--color-muted);
  }

  .similar-score {
    font-size: 0.75rem;
    color: var(--color-success);
    font-weight: 600;
  }

  .device-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 0.75rem;
  }

  .device-card {
    padding: 0.85rem;
    border-radius: var(--radius-sm);
    border: 1px solid var(--color-border);
    background: var(--color-surface-muted);
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
  }

  .device-name {
    margin: 0;
    font-weight: 600;
    color: var(--color-fg);
    overflow-wrap: anywhere;
    word-break: break-word;
  }

  .device-count {
    margin: 0;
    font-weight: 700;
    color: var(--color-primary);
  }

  .device-dates {
    margin: 0;
    font-size: 0.75rem;
    color: var(--color-muted);
  }

  .accordion-section {
    gap: 0;
    padding-top: 0;
    border-top: none;
  }

  .accordion-scroll-area .accordion-section + .accordion-section {
    border-top: 1px solid var(--color-border);
    padding-top: 0.75rem;
  }

  .accordion-trigger {
    display: flex;
    align-items: center;
    justify-content: space-between;
    width: 100%;
    height: 2.75rem;
    min-height: 2.75rem;
    max-height: 2.75rem;
    box-sizing: border-box;
    gap: 0.75rem;
    padding: 0;
    border: none;
    background: none;
    cursor: pointer;
    color: inherit;
    text-align: left;
    font: inherit;
  }

  .accordion-trigger:focus-visible {
    outline: 2px solid var(--focus-ring);
    outline-offset: 2px;
    border-radius: var(--radius-sm);
  }

  .accordion-trigger:hover .accordion-icon {
    color: var(--color-primary);
  }

  .accordion-icon {
    flex-shrink: 0;
    font-size: 0.85rem;
    color: var(--color-muted);
    transition: transform 200ms ease, color 150ms ease;
    transform: rotate(0deg);
  }

  .accordion-icon.expanded {
    transform: rotate(90deg);
  }

  .accordion-panel {
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
    padding-top: 0.75rem;
  }

  @media (max-width: 640px) {
    :global([data-scope='dialog'][data-part='positioner'].domain-detail-positioner) {
      padding: 0.5rem;
    }

    header {
      padding: 0.85rem 1rem;
    }

    .content {
      padding: 0.85rem 1rem calc(1.5rem + env(safe-area-inset-bottom, 0px));
      overflow-y: auto;
      -webkit-overflow-scrolling: touch;
    }

    .fixed-details {
      grid-template-columns: 1fr;
      gap: 0.75rem;
    }

    .fixed-details > section:last-child {
      flex-direction: column;
      align-items: stretch;
    }

    .fixed-details .actions {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      width: 100%;
    }

    .accordion-scroll-area {
      overflow: visible;
      flex: none;
      min-height: 0;
    }

    dl {
      grid-template-columns: 105px 1fr;
      gap: 0.3rem 0.5rem;
    }

    .device-grid {
      grid-template-columns: 1fr;
    }

    .accordion-trigger {
      height: 3rem;
      min-height: 3rem;
      max-height: 3rem;
    }

    .domain-detail-dialog {
      height: calc(100dvh - 1rem);
      max-height: calc(100dvh - 1rem);
    }

    .accordion-title {
      font-size: 0.9rem;
    }
  }
</style>
