<script lang="ts">
  import { api } from '$lib/api/client';
  
  const today = new Date();
  const defaultEndDate = today.toISOString().split('T')[0];
  const defaultStartDate = new Date(today);
  defaultStartDate.setDate(defaultStartDate.getDate() - 6);
  const defaultStart = defaultStartDate.toISOString().split('T')[0];

  let loading = $state(true);
  let summary: any = $state(null);
  let usageList: any[] = $state([]);
  let total = $state(0);
  let limit = $state(50);
  let offset = $state(0);
  let providerFilter = $state('');
  let modelFilter = $state('');
  let history: any = $state(null);
  let historyLoading = $state(false);
  let historyError = $state('');
  let historyStart = $state(defaultStart);
  let historyEnd = $state(defaultEndDate);
  let initialLoad = $state(false);

  $effect(() => {
    if (initialLoad) return;

    initialLoad = true;
    (async () => {
      await loadSummary();
      await loadUsage();
      await loadHistory();
    })();
  });
  
  async function loadSummary() {
    try {
      const result = await api.getUsageSummary();
      if (result) {
        summary = result;
      }
    } catch (e) {
      console.error('Failed to load summary:', e);
    }
  }
  
  async function loadUsage() {
    loading = true;
    try {
      const result = await api.getUsage({
        provider: providerFilter || undefined,
        model: modelFilter || undefined,
        limit,
        offset
      });
      if (result) {
        usageList = result.items || [];
        total = result.total || 0;
      }
    } catch (e) {
      console.error('Failed to load usage:', e);
    } finally {
      loading = false;
    }
  }

  async function loadHistory() {
    historyLoading = true;
    historyError = '';
    history = null;

    if (historyStart && historyEnd && historyStart > historyEnd) {
      historyError = 'Start date must be before end date.';
      historyLoading = false;
      return;
    }

    try {
      const result = await api.getCostHistory({
        start: historyStart || undefined,
        end: historyEnd || undefined
      });
      if (result) {
        history = result;
      }
    } catch (e) {
      console.error('Failed to load history:', e);
      historyError = 'Unable to load cost history right now.';
    } finally {
      historyLoading = false;
    }
  }
  
  function formatCost(cost: number): string {
    return cost.toFixed(4);
  }
  
  function formatTokens(tokens: number): string {
    if (tokens >= 1000000) return (tokens / 1000000).toFixed(1) + 'M';
    if (tokens >= 1000) return (tokens / 1000).toFixed(1) + 'K';
    return tokens.toString();
  }
</script>

<svelte:head>
  <title>Donut-Hole · Costs</title>
  <meta
    name="description"
    content="Track LLM provider usage, tokens, and spend with Donut-Hole."
  />
</svelte:head>

<div class="costs-page">
  <header class="page-header">
    <h1>AI Costs</h1>
    <p class="subtitle">Track LLM usage and costs across providers</p>
  </header>

  {#if true}
    <div class="summary-cards">
      <div class="summary-card">
        <div class="card-value">${(summary?.total_cost ?? 0).toFixed(2)}</div>
        <div class="card-label">Total Cost</div>
      </div>
      <div class="summary-card">
        <div class="card-value">{formatTokens(summary?.total_tokens ?? 0)}</div>
        <div class="card-label">Total Tokens</div>
      </div>
      <div class="summary-card">
        <div class="card-value">{summary?.total_requests ?? 0}</div>
        <div class="card-label">Total Requests</div>
      </div>
    </div>
    
    <section class="by-provider">
      <h2>By Provider</h2>
      <div class="provider-table">
        <table>
          <thead>
            <tr>
              <th>Provider</th>
              <th>Requests</th>
              <th>Tokens</th>
              <th>Cost</th>
            </tr>
          </thead>
          <tbody>
            {#each summary?.by_provider || [] as p}
              <tr>
                <td class="provider-name">{p.provider}</td>
                <td>{p.count}</td>
                <td>{formatTokens(p.tokens)}</td>
                <td class="cost">${formatCost(p.cost)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </section>
    
    <section class="by-model">
      <h2>By Model</h2>
      <div class="model-table">
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th>Provider</th>
              <th>Requests</th>
              <th>Tokens</th>
              <th>Cost</th>
            </tr>
          </thead>
          <tbody>
            {#each summary?.by_model || [] as m}
              <tr>
                <td class="model-name">{m.model}</td>
                <td>
                  <span class="provider-badge">{m.provider}</span>
                </td>
                <td>{m.count}</td>
                <td>{formatTokens(m.tokens)}</td>
                <td class="cost">${formatCost(m.cost)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </section>
  {/if}

  <section class="cost-history">
    <div class="section-header">
      <div>
        <h2>Cost history</h2>
        <p class="section-subtitle">Daily spending snapshots for the selected window.</p>
      </div>
      <div class="history-filters">
        <label>
          Start
          <input type="date" bind:value={historyStart} onchange={loadHistory} />
        </label>
        <label>
          End
          <input type="date" bind:value={historyEnd} onchange={loadHistory} />
        </label>
      </div>
    </div>

    {#if historyLoading}
      <div class="loading">Loading history…</div>
    {:else if historyError}
      <p class="section-error" role="status" aria-live="assertive">{historyError}</p>
    {:else if !history || history?.items?.length === 0}
      <div class="empty">No cost history found for that range.</div>
    {:else if history}
      <div class="history-summary">
        <span class="summary-pill">Total spend: ${history.total_cost?.toFixed(2) ?? '0.00'}</span>
        <span class="summary-pill">Period: {history.period?.start ?? historyStart} → {history.period?.end ?? historyEnd}</span>
      </div>
      <div class="history-table">
        <table>
          <thead>
            <tr>
              <th>Date</th>
              <th>Spend</th>
              <th>Providers</th>
              <th>Models</th>
            </tr>
          </thead>
          <tbody>
            {#each history.items as day}
              <tr>
                <td>{new Date(day.date).toLocaleDateString()}</td>
                <td class="cost">${formatCost(day.total_cost)}</td>
                <td>
                  <div class="chip-group">
                    {#each day.by_provider.slice(0, 2) as provider}
                      <span class="chip">{provider.provider} · {formatCost(provider.cost)}</span>
                    {/each}
                    {#if day.by_provider.length > 2}
                      <span class="chip chip-muted">+{day.by_provider.length - 2} more</span>
                    {/if}
                  </div>
                </td>
                <td>
                  <div class="chip-group">
                    {#each day.by_model.slice(0, 2) as model}
                      <span class="chip">{model.provider} / {model.model}</span>
                    {/each}
                    {#if day.by_model.length > 2}
                      <span class="chip chip-muted">+{day.by_model.length - 2} more</span>
                    {/if}
                  </div>
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </section>

  <section class="usage-history">
    <h2>Usage History</h2>
    
    <div class="filters">
      <input 
        type="text" 
        placeholder="Filter by provider..." 
        bind:value={providerFilter}
        oninput={loadUsage}
      />
      <input 
        type="text" 
        placeholder="Filter by model..." 
        bind:value={modelFilter}
        oninput={loadUsage}
      />
    </div>
    
    {#if loading}
      <div class="loading">Loading...</div>
    {:else if usageList.length === 0}
      <div class="empty">No usage data yet. Run some classifications to see costs.</div>
    {:else}
      <div class="usage-table">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Provider</th>
              <th>Model</th>
              <th>Input Tokens</th>
              <th>Output Tokens</th>
              <th>Total Tokens</th>
              <th>Domains</th>
              <th>Input Cost</th>
              <th>Output Cost</th>
              <th>Total Cost</th>
            </tr>
          </thead>
          <tbody>
            {#each usageList as u}
              <tr>
                <td class="time">{new Date(u.created_at).toLocaleString()}</td>
                <td class="provider-name">{u.provider}</td>
                <td class="model-name">{u.model}</td>
                <td>{formatTokens(u.input_tokens ?? 0)}</td>
                <td>{formatTokens(u.output_tokens ?? 0)}</td>
                <td>{formatTokens(u.total_tokens ?? 0)}</td>
                <td>{formatTokens(u.domain_count ?? 1)}</td>
                <td class="cost">${formatCost(u.input_cost ?? 0)}</td>
                <td class="cost">${formatCost(u.output_cost ?? 0)}</td>
                <td class="cost">${formatCost(u.total_cost ?? 0)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      
      {#if total > limit}
        <div class="pagination">
            <button 
              disabled={offset === 0}
              onclick={() => { offset = Math.max(0, offset - limit); loadUsage(); }}
            >
            Previous
          </button>
          <span>{offset + 1}-{Math.min(offset + limit, total)} of {total}</span>
            <button 
              disabled={offset + limit >= total}
              onclick={() => { offset += limit; loadUsage(); }}
            >
            Next
          </button>
        </div>
      {/if}
    {/if}
  </section>
</div>

<style>
  .costs-page {
    padding: 2rem;
    max-width: 1400px;
    margin: 0 auto;
  }
  
  .page-header {
    margin-bottom: 2rem;
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
  }

  .page-header h1 {
    font-size: 1.75rem;
    font-weight: 600;
    margin: 0;
  }

  .subtitle {
    margin: 0;
    color: var(--color-muted);
  }
  
  .summary-cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 1rem;
    margin-bottom: 2rem;
  }
  
  .summary-card {
    background: var(--color-surface);
    border: 1px solid var(--color-border);
    border-radius: 8px;
    padding: 1.5rem;
    text-align: center;
  }

  .cost-history {
    padding: 1.5rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-lg);
    background: var(--color-surface-muted);
    box-shadow: var(--color-elevated-shadow);
    margin-bottom: 2rem;
  }

  .section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    margin-bottom: 1rem;
  }

  .history-filters {
    display: flex;
    gap: 1rem;
    flex-wrap: wrap;
  }

  .history-filters label {
    display: flex;
    flex-direction: column;
    font-size: 0.75rem;
    color: var(--color-muted);
    gap: 0.35rem;
  }

  .history-filters input {
    padding: 0.5rem 0.65rem;
    border-radius: 6px;
    border: 1px solid var(--color-border);
    background: var(--color-surface);
    color: var(--color-fg);
  }

  .history-summary {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-bottom: 1rem;
  }

  .summary-pill {
    background: var(--color-surface);
    border: 1px solid var(--color-border);
    border-radius: 9999px;
    padding: 0.35rem 0.85rem;
    font-size: 0.85rem;
    color: var(--color-fg);
  }

  .history-table table {
    border-radius: 8px;
    overflow: hidden;
  }

  .chip-group {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }

  .chip {
    padding: 0.25rem 0.65rem;
    border-radius: 9999px;
    background: var(--color-surface);
    border: 1px solid var(--color-border);
    font-size: 0.75rem;
    color: var(--color-fg);
  }

  .chip-muted {
    opacity: 0.7;
  }
  
  .card-value {
    font-size: 2rem;
    font-weight: 700;
    color: var(--color-primary);
  }
  
  .card-label {
    font-size: 0.875rem;
    color: var(--color-muted);
    margin-top: 0.25rem;
  }
  
  section {
    margin-bottom: 2rem;
  }
  
  section h2 {
    font-size: 1.25rem;
    font-weight: 600;
    margin-bottom: 1rem;
  }
  
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.875rem;
  }
  
  th, td {
    text-align: left;
    padding: 0.75rem 1rem;
    border-bottom: 1px solid var(--color-border);
  }

  th {
    font-weight: 600;
    color: var(--color-muted);
    background: var(--color-surface-muted);
  }
  
  .provider-name, .model-name {
    font-weight: 500;
  }
  
  .cost {
    font-family: monospace;
    color: var(--color-success);
  }
  
  .provider-badge {
    display: inline-block;
    padding: 0.125rem 0.5rem;
    background: var(--color-info-bg);
    color: var(--color-info);
    border-radius: 9999px;
    font-size: 0.75rem;
    font-weight: 500;
  }
  
  .time {
    color: var(--color-muted);
    font-size: 0.75rem;
    white-space: nowrap;
  }
  
  .filters {
    display: flex;
    gap: 1rem;
    margin-bottom: 1rem;
  }
  
  .filters input {
    padding: 0.5rem 0.75rem;
    border: 1px solid var(--color-border);
    background: var(--color-surface);
    color: var(--color-fg);
    border-radius: 6px;
    font-size: 0.875rem;
  }
  
  .loading, .empty {
    text-align: center;
    padding: 2rem;
    color: var(--color-muted);
  }
  
  .pagination {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 1rem;
    margin-top: 1rem;
  }
  
  .pagination button {
    padding: 0.5rem 1rem;
    border: 1px solid var(--color-border);
    border-radius: 6px;
    background: var(--color-surface);
    color: var(--color-fg);
    cursor: pointer;
  }
  
  .pagination button:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  
  .pagination button:hover:not(:disabled) {
    background: var(--color-surface-muted);
  }

  @media (max-width: 768px) {
    .header, .section-header, .controls, .actions {
      flex-direction: column !important;
      align-items: stretch !important;
      gap: 0.75rem !important;
    }
    button, select, input {
      max-width: 100% !important;
    }
  }

  @media (max-width: 768px) {
    .costs-page {
      width: 100% !important;
      max-width: 100% !important;
      min-width: 0 !important;
      box-sizing: border-box !important;
      padding: 1rem !important;
      padding-bottom: 5.5rem !important;
    }
    .page-header {
      margin-bottom: 1rem !important;
    }
    .page-header h1 {
      font-size: 1.4rem !important;
    }
    .subtitle {
      font-size: 0.85rem !important;
    }
    .summary-cards {
      display: flex !important;
      flex-direction: column !important;
      gap: 0.6rem !important;
      margin-bottom: 1.25rem !important;
      width: 100% !important;
    }
    .summary-card {
      display: flex !important;
      flex-direction: row-reverse !important;
      justify-content: space-between !important;
      align-items: center !important;
      text-align: left !important;
      padding: 0.85rem 1rem !important;
      width: 100% !important;
      box-sizing: border-box !important;
    }
    .card-value {
      font-size: 1.35rem !important;
      line-height: 1.2 !important;
    }
    .card-label {
      font-size: 0.9rem !important;
      font-weight: 500 !important;
      margin-top: 0 !important;
    }
    .cost-history {
      padding: 1rem !important;
    }
    .section-header {
      flex-direction: column !important;
      align-items: stretch !important;
      gap: 0.75rem !important;
    }
    .history-filters {
      display: grid !important;
      grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
      gap: 0.6rem !important;
      width: 100%;
    }
    .history-filters label {
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      font-size: 0.8rem;
      min-width: 0;
    }
    .history-filters input[type="date"] {
      width: 100% !important;
      min-width: 0 !important;
      padding: 0.5rem 0.4rem !important;
      font-size: 0.85rem !important;
    }
    .filters {
      display: grid !important;
      grid-template-columns: 1fr !important;
      gap: 0.6rem !important;
    }
    .provider-table, .model-table, .history-table, .usage-table {
      width: 100%;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
    }
  }

  @media (max-width: 430px) {
    .cost-history {
      padding: 0.85rem !important;
      min-width: 0 !important;
      max-width: 100% !important;
      overflow: hidden !important;
    }
    .history-filters {
      grid-template-columns: 1fr !important;
    }
    .history-filters input[type="date"] {
      width: 100% !important;
      min-width: 0 !important;
      max-width: 100% !important;
      box-sizing: border-box !important;
    }
    .history-table {
      display: block !important;
      width: 100% !important;
      max-width: 100% !important;
      overflow-x: auto !important;
      -webkit-overflow-scrolling: touch !important;
    }
    .history-table table {
      min-width: 480px;
    }
  }
</style>
