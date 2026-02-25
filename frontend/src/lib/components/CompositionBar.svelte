<script lang="ts">
  type CompositionEntry = { label: string; value: number; color?: string };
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
    <div 
      class="segment" 
      style="width: {segment.width}%; background: {segment.color};"
      title="{segment.label}: {segment.value}"
    ></div>
  {/each}
</div>

{#if data.length > 0}
  <div class="legend">
    {#each segments() as segment}
      <div class="legend-item">
        <span class="dot" style="background: {segment.color};"></span>
        <span class="label">{segment.label}</span>
        <span class="value">{segment.value}</span>
      </div>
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
</style>
