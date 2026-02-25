<script lang="ts">
  type DataPoint = { timestamp: string; count: number };

  const {
    data = [],
    title = 'Query Timeline',
    height = 280
  } = $props<{
    data?: DataPoint[];
    title?: string;
    height?: number;
  }>();

  const chartWidth = 100;
  const viewBoxWidth = chartWidth;
  const padding = { top: 20, right: 10, bottom: 40, left: 10 };

  const maxCount = $derived(() => Math.max(...data.map((d: DataPoint) => d.count), 1));
  const chartAreaHeight = $derived(() => height - padding.top - padding.bottom);
  const chartAreaWidth = $derived(() => viewBoxWidth - padding.left - padding.right);

  type ChartBar = {
    x: number;
    y: number;
    width: number;
    height: number;
    count: number;
    timestamp: string;
  };

  type AxisTick = {
    y: number;
    value: number;
  };

  type AxisLabel = {
    timestamp: string;
    x: number;
  };

  const bars = $derived(() => {
    const currentHeight = chartAreaHeight();
    const currentWidth = chartAreaWidth();
    const currentMax = maxCount();
    const gap = 2;
    return data.map((d: DataPoint, i: number): ChartBar => {
      const barH = currentMax > 0 ? (d.count / currentMax) * currentHeight : 0;
      const totalBarSpace = data.length > 0 ? currentWidth / data.length : 0;
      const w = Math.max(4, totalBarSpace - gap);
      const x = padding.left + i * totalBarSpace + (totalBarSpace - w) / 2;
      const y = padding.top + currentHeight - barH;
      return {
        x,
        y,
        width: w,
        height: barH,
        count: d.count,
        timestamp: d.timestamp
      };
    });
  });

  const yAxisTicks = $derived(() => {
    const currentHeight = chartAreaHeight();
    const currentMax = maxCount();
    return [0, 0.25, 0.5, 0.75, 1].map(ratio => ({
      y: padding.top + currentHeight * (1 - ratio),
      value: Math.round(currentMax * ratio)
    }));
  });

  const xAxisLabels = $derived(() => {
    const step = data.length > 0 ? Math.ceil(data.length / 6) : 1;
    const columnWidth = data.length > 0 ? chartAreaWidth() / data.length : 0;
    return data
      .map((d: DataPoint, i: number): AxisLabel => ({
        timestamp: d.timestamp,
        x: padding.left + i * columnWidth + columnWidth / 2
      }))
      .filter((_: AxisLabel, i: number) => step <= 1 || i % step === 0);
  });

  function formatTime(timestamp: string): string {
    const date = new Date(timestamp);
    const hours = date.getHours().toString().padStart(2, '0');
    const minutes = date.getMinutes().toString().padStart(2, '0');
    return `${hours}:${minutes}`;
  }

  function formatDate(timestamp: string): string {
    const date = new Date(timestamp);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  }

  function getTooltipLabel(timestamp: string): string {
    const date = new Date(timestamp);
    return date.toLocaleString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  }
</script>

<div class="chart-container">
  <div class="chart-header">
    <h3 class="chart-title">{title}</h3>
    {#if data.length > 0}
      <span class="chart-subtitle">{formatDate(data[0].timestamp)} - {formatDate(data[data.length - 1].timestamp)}</span>
    {/if}
  </div>

  {#if data.length === 0}
    <div class="empty-state">
      <svg class="empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
        <path d="M3 3v18h18" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M7 16l4-4 4 4 5-6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
      <p>No query data available</p>
    </div>
  {:else}
    <div class="chart-wrapper" style="height: {height}px;">
        <svg 
          viewBox="0 0 {viewBoxWidth} {height}" 
        preserveAspectRatio="none"
        class="chart-svg"
      >
        <!-- Grid lines -->
        {#each yAxisTicks() as tick}
          <line
            x1={padding.left}
            x2={viewBoxWidth - padding.right}
            y1={tick.y}
            y2={tick.y}
            class="grid-line"
          />
        {/each}

        <!-- Y-axis labels -->
        {#each yAxisTicks() as tick}
          <text
            x={padding.left - 4}
            y={tick.y + 3}
            class="axis-label y-label"
          >
            {tick.value}
          </text>
        {/each}

        <!-- Bars -->
        {#each bars() as bar, i}
          <rect
            x={bar.x}
            y={bar.y}
            width={bar.width}
            height={bar.height}
            class="bar"
            rx="2"
            ry="2"
          >
            <title>{getTooltipLabel(bar.timestamp)}: {bar.count} queries</title>
          </rect>
        {/each}

        <!-- X-axis labels -->
        {#each xAxisLabels() as label}
          <text
            x={label.x}
            y={height - 8}
            class="axis-label x-label"
          >
            {formatTime(label.timestamp)}
          </text>
        {/each}
      </svg>

      <!-- Gradient overlay for visual depth -->
      <div class="gradient-overlay"></div>
    </div>
  {/if}
</div>

<style>
  .chart-container {
    background: var(--color-surface);
    border-radius: 12px;
    border: 1px solid var(--color-border);
    padding: 1.25rem;
    box-shadow: var(--color-elevated-shadow);
  }

  .chart-header {
    display: flex;
    align-items: baseline;
    gap: 0.75rem;
    margin-bottom: 1rem;
  }

  .chart-title {
    font-size: 0.9375rem;
    font-weight: 600;
    color: var(--color-fg);
    margin: 0;
  }

  .chart-subtitle {
    font-size: 0.75rem;
    color: var(--color-muted);
  }

  .chart-wrapper {
    position: relative;
    width: 100%;
    overflow: hidden;
  }

  .chart-svg {
    width: 100%;
    height: 100%;
    display: block;
  }

  .grid-line {
    stroke: var(--color-chart-grid);
    stroke-width: 0.5;
  }

  .axis-label {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    font-size: 6px;
    fill: var(--color-chart-axis);
    text-anchor: end;
  }

  .x-label {
    text-anchor: middle;
  }

  .bar {
    fill: var(--color-chart-bar);
    transition: opacity 0.15s ease;
  }

  .bar:hover {
    fill: var(--color-chart-bar-hover);
    opacity: 0.9;
  }

  .gradient-overlay {
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 40%;
    background: var(--color-chart-gradient);
    pointer-events: none;
    border-radius: 0 0 8px 8px;
  }

  .empty-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    height: 200px;
    color: var(--color-empty-text);
  }

  .empty-icon {
    width: 48px;
    height: 48px;
    margin-bottom: 0.75rem;
    opacity: 0.5;
  }

  .empty-state p {
    margin: 0;
    font-size: 0.875rem;
  }

  /* Responsive adjustments */
  @media (max-width: 640px) {
    .chart-container {
      padding: 1rem;
    }

    .chart-title {
      font-size: 0.875rem;
    }
  }
</style>
