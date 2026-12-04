<script lang="ts">
  import { api } from '$lib/api/client';
  import StatsCard from '$lib/components/StatsCard.svelte';
  import CompositionBar from '$lib/components/CompositionBar.svelte';
  import { show, snackbar } from '$lib/utils/toast';
  import TimeSeriesWidget from '$lib/components/TimeSeriesWidget.svelte';
  import Radar from 'lucide-svelte/icons/radar';
  import BrainCircuit from 'lucide-svelte/icons/brain-circuit';
  import Loader2 from 'lucide-svelte/icons/loader-2';

  let stats: any = $state(null);
  let autoRules: Array<{ category: string; min_confidence: number; action: string; is_active: boolean }> = $state([]);
  let applyingRules = $state(false);
  let decisionSources = $state<{ auto_total: number; auto_allow: number; auto_block: number; manual_total: number; manual_allow: number; manual_block: number } | null>(null);

  async function fetchAutoRules() {
    const token = api.getToken();
    const res = await fetch("/api/v1/decisions/rules", {
      credentials: "include",
      headers: token ? { Authorization: `Bearer ${token}` } : {}
    });
    if (res.ok) {
      const list = await res.json();
      if (Array.isArray(list)) autoRules = list;
    }
    const srcRes = await fetch("/api/v1/stats/decision-sources", { credentials: "include", headers: token ? { Authorization: `Bearer ${token}` } : {} });
    if (srcRes.ok) decisionSources = await srcRes.json();
  }

  async function handleRunRules() {
    try {
      applyingRules = true;
      const token = api.getToken();
      const res = await fetch("/api/v1/decisions/rules/apply", {
        method: "POST",
        credentials: "include",
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      if (res.ok) {
        const data = await res.json();
        try {
          const freshStats = await api.getStats();
          if (freshStats) stats = freshStats;
        } catch (_) {}
        await fetchAutoRules();
        show(`Auto-decisions applied to ${data.applied} domains.`, "success");
      } else {
        show(`Failed to run rules (${res.status}).`, "error");
      }
    } catch (e) {
      show("Failed to run auto-decision rules.", "error");
    } finally {
      applyingRules = false;
    }
  }
  let loading = $state(true);
  let scanning = $state(false);
  let analyzing = $state(false);
  let initialLoad = $state(false);
  let timeseriesPeriod: 'day' | 'week' | 'month' = 'week';
  type TrendDirection = 'up' | 'down' | 'neutral';

  function resolveTrend(value: any, key: string, fallback: TrendDirection) {
    const trend = value?.trends?.[key];
    const direction = (trend?.direction as TrendDirection) ?? fallback;
    const percent = typeof trend?.percent === 'number' ? trend.percent : null;
    return { direction, percent };
  }

  let totalTrend = $derived(
    stats
      ? resolveTrend(stats, 'total_domains', 'up')
      : resolveTrend(null, 'total_domains', 'up')
  );
  let pendingTrend = $derived(
    stats
      ? resolveTrend(stats, 'pending_review', 'up')
      : resolveTrend(null, 'pending_review', 'up')
  );
  let blockedTrend = $derived(
    stats
      ? resolveTrend(stats, 'block', 'down')
      : resolveTrend(null, 'block', 'down')
  );
  let approvedTrend = $derived(
    stats
      ? resolveTrend(stats, 'approve', 'up')
      : resolveTrend(null, 'approve', 'up')
  );

  async function handleScan() {
    try {
      scanning = true;
      snackbar('Fetching domains from Pi-hole...');
      await api.ingestDomains();
      stats = await api.getStats();
      show('Pi-hole scan completed successfully.', 'success');
    } catch (e) {
      console.error('Failed to scan:', e);
      show('Scan failed: ' + (e instanceof Error ? e.message : String(e)), 'error');
    } finally {
      scanning = false;
    }
  }

  async function handleAnalyze() {
    try {
      analyzing = true;
      snackbar('Analyzing domains...');
      await api.analyzeAllDomains();
      stats = await api.getStats();
      show('Analysis complete!', 'success');
    } catch (e) {
      console.error('Failed to analyze:', e);
      show('Analysis failed: ' + (e instanceof Error ? e.message : String(e)), 'error');
    } finally {
      analyzing = false;
    }
  }

  $effect(() => {
    if (initialLoad) return;

    initialLoad = true;

    (async () => {
      try {
        stats = await api.getStats();
        await fetchAutoRules();
      } catch (e) {
        console.error('Failed to load stats:', e);
      } finally {
        loading = false;
      }
    })();
  });

  let categorySortOrder = $state<'desc' | 'asc'>('desc');

  let categoryData = $derived(
    stats
      ? Object.entries(stats.by_category)
          .map(([label, value]) => ({
            label,
            value: value as number,
            href: `/domains?category=${encodeURIComponent(label)}`
          }))
          .sort((a, b) => (categorySortOrder === 'desc' ? b.value - a.value : a.value - b.value))
      : []
  );

  let decisionData = $derived(
    stats
      ? Object.entries(stats.by_decision).map(([label, value]) => {
          const norm = label.toLowerCase();
          const status = norm === 'block' ? 'BLOCKED' : norm === 'allow' || norm === 'approve' ? 'ALLOWED' : 'PENDING';
          return {
            label,
            value: value as number,
            href: `/domains?status=${status}`
          };
        })
      : []
  );

  function getTotalDeviceQueries(devices: any[]): number {
    return (devices ?? []).reduce((sum, d) => sum + (d.query_count || 0), 0);
  }

  function getDeviceSharePct(device: any, statsObj: any): number {
    const denom = statsObj?.total_requests || getTotalDeviceQueries(statsObj?.top_devices) || 1;
    return Math.round(((device?.query_count || 0) / denom) * 100);
  }

  function getDeviceBarWidth(device: any, devices: any[]): number {
    const maxQ = Math.max(...(devices ?? []).map((d) => d.query_count || 0), 1);
    return Math.max(4, Math.round(((device?.query_count || 0) / maxQ) * 100));
  }

  function getDeviceTypeLabel(name: string): string {
    if (!name) return "LAN Host";
    if (name.includes(":")) return "IPv6 Client";
    const parts = name.split(".");
    if (parts.length === 4 && parts.every((p) => p !== "" && !isNaN(Number(p)))) {
      return "IPv4 Client";
    }
    return "LAN Host";
  }
</script>

<svelte:head>
  <title>Donut-Hole · Dashboard</title>
  <meta
    name="description"
    content="Monitor domains, classifications, and alerts with the Donut-Hole dashboard."
  />
</svelte:head>

<div class="page">
  <div class="header">
    <h1>Dashboard</h1>
    <div class="actions">
      <button class="btn-primary" onclick={handleScan} disabled={scanning}>
        {#if scanning}
          <Loader2 size={16} class="spin" aria-hidden="true" /> Scanning&hellip;
        {:else}
          <Radar size={16} aria-hidden="true" /> Scan Pi-hole
        {/if}
      </button>
      <button class="btn-secondary" onclick={handleAnalyze} disabled={analyzing || scanning}>
        {#if analyzing}
          <Loader2 size={16} class="spin" aria-hidden="true" /> Analyzing&hellip;
        {:else}
          <BrainCircuit size={16} aria-hidden="true" /> Analyze All
        {/if}
      </button>
    </div>
  </div>
  
  {#if loading}
    <div class="loading">Loading...</div>
  {:else if stats}
    <div class="stats-grid" class:dimmed={scanning || analyzing}>
      <a class="stat-card-link" href="/domains">
        <StatsCard 
          title="Total Domains" 
          value={stats.total_domains}
          subtitle="tracked domains"
          trendDirection={totalTrend.direction}
          trendPercent={totalTrend.percent}
        />
      </a>
      <a class="stat-card-link" href="/domains?status=PENDING">
        <StatsCard 
          title="Pending Review" 
          value={stats.pending_review}
          subtitle="awaiting decision"
          trendDirection={pendingTrend.direction}
          trendPercent={pendingTrend.percent}
        />
      </a>
      <a class="stat-card-link" href="/domains?status=BLOCKED">
        <StatsCard 
          title="Blocked" 
          value={stats.by_decision?.block || 0}
          subtitle="blocked domains"
          trendDirection={blockedTrend.direction}
          trendPercent={blockedTrend.percent}
        />
      </a>
      <a class="stat-card-link" href="/domains?status=ALLOWED">
        <StatsCard 
          title="Approved" 
          value={(stats.by_decision?.allow ?? 0) + (stats.by_decision?.approve ?? 0)}
          subtitle="allowed domains"
          trendDirection={approvedTrend.direction}
          trendPercent={approvedTrend.percent}
        />
      </a>
    </div>
    
    <div class="charts" class:dimmed={scanning || analyzing}>
      <div class="chart-card">
        <div class="chart-card-header">
          <h2>By Category</h2>
          <button
            type="button"
            class="sort-toggle-btn"
            onclick={() => (categorySortOrder = categorySortOrder === 'desc' ? 'asc' : 'desc')}
            title={categorySortOrder === 'desc' ? 'Sorted descending (highest first)' : 'Sorted ascending (lowest first)'}
          >
            {categorySortOrder === 'desc' ? '↓ High–Low' : '↑ Low–High'}
          </button>
        </div>
        <CompositionBar data={categoryData} total={stats.total_domains} />
      </div>

      <div class="chart-card">
        <h2>By Decision</h2>
        <CompositionBar data={decisionData} total={stats.total_domains} />
      </div>
    </div>

    <div class="chart-card auto-rules-card" class:dimmed={scanning || analyzing}>
      <div class="auto-rules-header">
        <h2>Auto-Decision Rules</h2>
        <div class="auto-rules-actions">
          <a href="/settings" class="rules-link">Configure &rarr;</a>
          <button class="btn-secondary btn-sm" onclick={handleRunRules} disabled={applyingRules}>
            {applyingRules ? "Running..." : "Run Rules Now"}
          </button>
        </div>
      </div>
      {#if autoRules.length === 0}
        <p class="muted-text">No auto-decision rules configured.</p>
      {:else}
        <div class="rules-pills">
          {#each autoRules as rule}
            <div class="rule-pill" class:inactive={!rule.is_active}>
              <span class="rule-cat">{rule.category}</span>
              <span class="rule-badge" class:block={rule.action === "block"} class:allow={rule.action === "approve"}>
                {rule.action === "block" ? "Block" : "Allow"} &ge; {rule.min_confidence}%
              </span>
            </div>
          {/each}
        </div>
      {/if}
      {#if decisionSources}
        <div class="source-summary">
          <div class="source-item"><span class="source-dot auto"></span><strong>Auto-AI:</strong> {decisionSources.auto_total} total ({decisionSources.auto_allow} allow, {decisionSources.auto_block} block)</div>
          <div class="source-item"><span class="source-dot manual"></span><strong>Manual:</strong> {decisionSources.manual_total} total ({decisionSources.manual_allow} allow, {decisionSources.manual_block} block)</div>
        </div>
      {/if}
    </div>

    <section class="time-series-section" class:dimmed={scanning || analyzing}>
      <TimeSeriesWidget
        period={timeseriesPeriod}
        title="Requests by Category"
        emptyMessage="No request history yet."
      />
    </section>

    {#if stats.top_devices?.length > 0}
      <div class="devices-card" class:dimmed={scanning || analyzing}>
        <div class="devices-card-header">
          <div>
            <h2>Top Devices</h2>
            <p class="devices-subtitle">DNS activity across {stats.top_devices.length} active LAN {stats.top_devices.length === 1 ? "device" : "devices"}</p>
          </div>
          <span class="devices-total-pill">{getTotalDeviceQueries(stats.top_devices).toLocaleString()} queries</span>
        </div>

        <div class="devices-list" class:scrollable={stats.top_devices.length > 5}>
          {#each stats.top_devices as device, idx (device.device_name)}
            <a
              class="device-row"
              href={`/domains?device=${encodeURIComponent(device.device_name)}`}
              aria-label={`View domains queried by ${device.device_name}`}
            >
              <div class="device-row-main">
                <div class="device-identity">
                  <span class="device-rank" class:top-1={idx === 0} class:top-2={idx === 1} class:top-3={idx === 2}>
                    #{idx + 1}
                  </span>
                  <div class="device-title-group">
                    <span class="device-hostname" title={device.device_name}>{device.device_name}</span>
                    <span class="device-type-tag">{getDeviceTypeLabel(device.device_name)}</span>
                  </div>
                </div>

                <div class="device-metrics">
                  <div class="device-metric">
                    <span class="metric-value">{(device.query_count || 0).toLocaleString()}</span>
                    <span class="metric-label">queries ({getDeviceSharePct(device, stats)}%)</span>
                  </div>
                  <div class="device-metric">
                    <span class="metric-value">{(device.unique_domains || 0).toLocaleString()}</span>
                    <span class="metric-label">{device.unique_domains === 1 ? "domain" : "domains"}</span>
                  </div>
                </div>
              </div>

              <div class="device-bar-track" aria-hidden="true">
                <div class="device-bar-fill" style:width={`${getDeviceBarWidth(device, stats.top_devices)}%`}></div>
              </div>
            </a>
          {/each}
        </div>
      </div>
    {/if}
  {/if}
</div>

<style>
  .page {
    padding: 1.5rem;
  }
  
  h1 {
    margin-bottom: 1.5rem;
    font-size: 1.5rem;
    font-weight: 600;
  }
  
  .loading {
    padding: 2rem;
    text-align: center;
    color: var(--color-muted);
  }
  
  .header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 1.5rem;
  }
  
  .header h1 {
    margin: 0;
    font-size: 1.5rem;
    font-weight: 600;
  }
  
  .actions {
    display: flex;
    gap: 0.5rem;
  }
  
  .btn-primary, .btn-secondary {
    padding: 0.75rem 1.5rem;
    border: none;
    border-radius: 6px;
    cursor: pointer;
    font-weight: 500;
    font-size: 0.9rem;
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    transition: background 150ms ease, opacity 150ms ease;
  }
  
  .btn-primary {
    background: var(--color-primary);
    color: var(--color-on-primary);
  }

  .btn-primary:hover {
    background: var(--color-primary-strong);
  }

  .btn-secondary {
    background: var(--color-info);
    color: var(--color-on-info);
  }

  .btn-secondary:hover {
    background: var(--color-info-border);
  }
  
  .btn-primary:disabled, .btn-secondary:disabled {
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

  /* Dim dashboard content during operations without hiding it */
  .dimmed {
    opacity: 0.55;
    pointer-events: none;
    transition: opacity 200ms ease;
  }
  
  .stats-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 1rem;
    margin-bottom: 1.5rem;
    transition: opacity 200ms ease;
  }
  
  .charts {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: 1rem;
    margin-bottom: 1.5rem;
    transition: opacity 200ms ease;
  }
  
  .chart-card, .devices-card {
    background: var(--color-surface);
    padding: 1.25rem;
    border-radius: 8px;
    border: 1px solid var(--color-border);
    transition: opacity 200ms ease;
  }

  .time-series-section {
    margin-bottom: 1.5rem;
  }

  h2 {
    font-size: 1rem;
    font-weight: 600;
    margin-bottom: 1rem;
    color: var(--color-fg);
  }
  
  table {
    width: 100%;
    border-collapse: collapse;
  }
  
  th, td {
    padding: 0.75rem;
    text-align: left;
    border-bottom: 1px solid var(--color-border);
  }

  th {
    font-weight: 500;
    color: var(--color-muted);
    font-size: 0.875rem;
  }

  @media (prefers-reduced-motion: reduce) {
    :global(.spin) {
      animation: none;
    }
  }
  .auto-rules-card {
    background: var(--color-surface);
    border: 1px solid var(--color-border);
    border-radius: 8px;
    padding: 1.25rem;
    margin-bottom: 1.5rem;
  }
  .auto-rules-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.85rem;
    gap: 0.5rem;
    flex-wrap: wrap;
  }
  .auto-rules-header h2 {
    margin: 0;
    font-size: 1rem;
    font-weight: 600;
  }
  .auto-rules-actions {
    display: flex;
    align-items: center;
    gap: 0.75rem;
  }
  .rules-link {
    font-size: 0.85rem;
    color: var(--color-primary);
    text-decoration: none;
    font-weight: 500;
  }
  .btn-sm {
    padding: 0.4rem 0.85rem;
    font-size: 0.82rem;
  }
  .rules-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 0.6rem;
  }
  .rule-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.4rem 0.75rem;
    border: 1px solid var(--color-border);
    border-radius: 6px;
    background: var(--color-surface-muted);
    font-size: 0.85rem;
  }
  .rule-pill.inactive {
    opacity: 0.45;
  }
  .rule-cat {
    font-weight: 600;
  }
  .rule-badge {
    padding: 0.15rem 0.45rem;
    border-radius: 4px;
    font-size: 0.78rem;
    font-weight: 600;
  }
  .rule-badge.block {
    background: rgba(239, 68, 68, 0.15);
    color: #ef4444;
  }
  .rule-badge.allow {
    background: rgba(34, 197, 94, 0.15);
    color: #22c55e;
  }
  .muted-text {
    font-size: 0.875rem;
    color: var(--color-muted);
    margin: 0;
  }
  .source-summary { display: flex; flex-wrap: wrap; gap: 1.25rem; margin-top: 0.9rem; padding-top: 0.75rem; border-top: 1px solid var(--color-border); font-size: 0.85rem; }
  .source-item { display: inline-flex; align-items: center; gap: 0.45rem; }
  .source-dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
  .source-dot.auto { background: #818cf8; }
  .source-dot.manual { background: #f59e0b; }

  /* Mobile: stack header, let buttons wrap */
  @media (max-width: 768px) {
    .header {
      flex-direction: column;
      align-items: flex-start;
      gap: 0.75rem;
    }
    .actions {
      flex-wrap: wrap;
      width: 100%;
    }
    .btn-primary, .btn-secondary {
      flex: 1;
      padding: 0.6rem 0.9rem;
      white-space: nowrap;
    }
  }

  .stat-card-link {
    display: block;
    text-decoration: none;
    color: inherit;
    border-radius: 12px;
    transition: transform 0.15s ease, box-shadow 0.15s ease;
  }
  .stat-card-link:hover {
    transform: translateY(-2px);
  }

  .chart-card-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-bottom: 1rem;
  }
  .chart-card-header h2 {
    margin: 0;
  }
  .sort-toggle-btn {
    padding: 0.25rem 0.6rem;
    font-size: 0.75rem;
    font-weight: 500;
    border: 1px solid var(--color-border);
    border-radius: 6px;
    background: var(--color-surface);
    color: var(--color-fg);
    cursor: pointer;
    white-space: nowrap;
  }
  .sort-toggle-btn:hover {
    background: var(--color-surface-muted);
  }

  .devices-card-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.75rem;
    margin-bottom: 1rem;
  }
  .devices-card-header h2 {
    margin: 0;
  }
  .devices-subtitle {
    margin: 0.2rem 0 0;
    font-size: 0.8rem;
    color: var(--color-muted);
  }
  .devices-total-pill {
    padding: 0.25rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.78rem;
    font-weight: 600;
    background: var(--color-surface-muted);
    border: 1px solid var(--color-border);
    color: var(--color-fg);
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  .devices-list {
    display: flex;
    flex-direction: column;
    gap: 0.65rem;
  }
  .devices-list.scrollable {
    max-height: 22rem;
    overflow-y: auto;
    padding-right: 0.25rem;
    scrollbar-width: thin;
  }

  .device-row {
    padding: 0.75rem 0.9rem;
    border-radius: 10px;
    border: 1px solid var(--color-border);
    background: var(--color-surface-muted);
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
    text-decoration: none;
    color: inherit;
    cursor: pointer;
    transition: border-color 0.15s ease, transform 0.15s ease;
  }
  .device-row:hover {
    border-color: var(--color-primary);
  }
  .device-row-main {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
  }
  .device-identity {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    min-width: 0;
  }
  .device-rank {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 1.85rem;
    height: 1.65rem;
    padding: 0 0.4rem;
    border-radius: 6px;
    font-size: 0.75rem;
    font-weight: 700;
    background: var(--color-surface);
    border: 1px solid var(--color-border);
    color: var(--color-muted);
    flex-shrink: 0;
    font-variant-numeric: tabular-nums;
  }
  .device-rank.top-1 {
    background: rgba(245, 158, 11, 0.16);
    border-color: rgba(245, 158, 11, 0.45);
    color: #f59e0b;
  }
  .device-rank.top-2 {
    background: rgba(148, 163, 184, 0.18);
    border-color: rgba(148, 163, 184, 0.45);
    color: #94a3b8;
  }
  .device-rank.top-3 {
    background: rgba(217, 119, 6, 0.16);
    border-color: rgba(217, 119, 6, 0.4);
    color: #d97706;
  }
  .device-title-group {
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
    min-width: 0;
  }
  .device-hostname {
    font-weight: 600;
    font-size: 0.92rem;
    color: var(--color-fg);
    overflow-wrap: anywhere;
    word-break: break-word;
  }
  .device-type-tag {
    font-size: 0.72rem;
    color: var(--color-muted);
  }
  .device-metrics {
    display: flex;
    align-items: center;
    gap: 1.15rem;
    flex-shrink: 0;
  }
  .device-metric {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    font-variant-numeric: tabular-nums;
  }
  .metric-value {
    font-weight: 700;
    font-size: 0.92rem;
    color: var(--color-fg);
  }
  .metric-label {
    font-size: 0.72rem;
    color: var(--color-muted);
  }
  .device-bar-track {
    width: 100%;
    height: 5px;
    border-radius: 9999px;
    background: var(--color-surface);
    overflow: hidden;
  }
  .device-bar-fill {
    height: 100%;
    border-radius: 9999px;
    background: linear-gradient(90deg, var(--color-primary, #6366f1), #818cf8);
    transition: width 0.3s ease;
  }
  @media (max-width: 640px) {
    .device-row-main {
      flex-direction: column;
      align-items: stretch;
      gap: 0.5rem;
    }
    .device-metrics {
      justify-content: space-between;
      padding-left: 2.5rem;
    }
    .device-metric {
      flex-direction: row;
      align-items: baseline;
      gap: 0.35rem;
    }
  }
</style>
