<script lang="ts">
  type CompositionEntry = { label: string; value: number; color?: string; href?: string };
  type Segment = CompositionEntry & { color: string; width: number };

  const {
    data = [] as CompositionEntry[],
    total = 0
  } = $props<{
    data?: CompositionEntry[];
    total?: number;
  }>();

  const defaultColors = [
    'var(--palette-chart-step-1)',
    'var(--palette-chart-step-2)',
    'var(--palette-chart-step-3)',
    'var(--palette-chart-step-4)',
    'var(--palette-chart-step-5)',
    'var(--palette-chart-step-6)',
    'var(--palette-chart-step-7)',
    'var(--palette-chart-step-8)',
    'var(--palette-chart-step-9)',
    'var(--palette-chart-step-10)'
  ];

  const segments = $derived(() => data.map((item: CompositionEntry, i: number): Segment => ({
    ...item,
    width: total > 0 ? (item.value / total * 100) : 0,
    color: item.color || defaultColors[i % defaultColors.length]
  })));
</script>

<div class="composition-bar">
  {#each segments() as segment}
    {#if segment.href}
      <a
        class="segment segment-link"
        href={segment.href}
        style="width: {segment.width}%; background: {segment.color};"
        title="{segment.label}: {segment.value}"
        aria-label="{segment.label}: {segment.value}"
      ></a>
    {:else}
      <div 
        class="segment" 
        style="width: {segment.width}%; background: {segment.color};"
        title="{segment.label}: {segment.value}"
      ></div>
    {/if}
  {/each}
</div>

{#if data.length > 0}
  <div class="legend">
    {#each segments() as segment}
      {#if segment.href}
        <a class="legend-item legend-link" href={segment.href}>
          <span class="dot" style="background: {segment.color};"></span>
          <span class="label">{segment.label}</span>
          <span class="value">{segment.value}</span>
        </a>
      {:else}
        <div class="legend-item">
          <span class="dot" style="background: {segment.color};"></span>
          <span class="label">{segment.label}</span>
          <span class="value">{segment.value}</span>
        </div>
      {/if}
    {/each}
  </div>
{/if}

<style>
  .composition-bar {
    display: flex;
    height: 12px;
    border-radius: 6px;
    overflow: hidden;
    background: var(--color-composition-bg);
  }
  
  .segment {
    height: 100%;
    transition: width 0.3s ease;
  }
  
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: 1rem;
    margin-top: 0.75rem;
  }
  
  .legend-item {
    display: flex;
    align-items: center;
    gap: 0.375rem;
    font-size: 0.75rem;
  }
  
  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
  }
  
  .label {
    color: var(--color-fg);
  }

  .value {
    color: var(--color-muted);
  }

  .segment-link {
    display: block;
    text-decoration: none;
  }
  .segment-link:hover {
    filter: brightness(1.12);
  }
  .legend-link {
    text-decoration: none;
    padding: 0.15rem 0.35rem;
    border-radius: 4px;
    transition: background 0.15s ease;
  }
  .legend-link:hover {
    background: var(--color-surface-muted, rgba(148, 163, 184, 0.15));
  }
</style>
