<script lang="ts">
  import { UiCard } from '$wrappers';

  type TrendDirection = 'up' | 'down' | 'neutral';

  const {
    title = '',
    value = '',
    subtitle = '',
    icon = '',
    trendDirection = 'neutral',
    trendPercent = null
  } = $props<{
    title?: string;
    value?: string | number;
    subtitle?: string;
    icon?: string;
    trendDirection?: TrendDirection;
    trendPercent?: number | null;
  }>();

  const trendSymbol: Record<TrendDirection, string> = {
    up: '▲',
    down: '▼',
    neutral: '▶'
  };

  function getDirection(): TrendDirection {
    return (trendDirection ?? 'neutral') as TrendDirection;
  }

  function getShowTrend(): boolean {
    const direction = getDirection();
    return trendPercent !== null || direction !== 'neutral';
  }

  function getTrendLabel(): string {
    const direction = getDirection();
    if (trendPercent !== null) {
      return `${trendPercent}%`;
    }
    return direction === 'up'
      ? 'Up'
      : direction === 'down'
        ? 'Down'
        : 'Stable';
  }

  function getSlug(): string {
    return (
      title
        .trim()
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-+|-+$/g, '') || 'stat'
    );
  }

  function getAriaLabel(): string {
    const direction = getDirection();
    const showTrend = getShowTrend();
    const percentSuffix = trendPercent !== null ? ` ${trendPercent}%` : '';
    return `Stat ${title}${showTrend ? `, trend ${direction}${percentSuffix}` : ''}`;
  }
</script>

<article class="stats-card" aria-label={getAriaLabel()} data-testid={`statscard-${getSlug()}`}>
  <UiCard>
    <div class="content-wrap">
      {#if icon}
        <div class="icon" aria-hidden="true">
          {@html icon}
        </div>
      {/if}
      <div class="content">
        <div class="title">{title}</div>
        <div class="value">{value}</div>
        {#if subtitle}
          <div class="subtitle">{subtitle}</div>
        {/if}
        {#if getShowTrend()}
          {@const direction = getDirection()}
          <div class={`trend trend-${direction}`} data-trend-direction={direction}>
            <span class="trend-icon" aria-hidden="true">{trendSymbol[direction]}</span>
            <span class="trend-value">{getTrendLabel()}</span>
          </div>
        {/if}
      </div>
    </div>
  </UiCard>
</article>

<style>
  .content-wrap {
    display: flex;
    gap: 1rem;
  }

  .icon {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 48px;
    height: 48px;
    border-radius: var(--radius-md);
    background: var(--color-info-bg);
    color: var(--color-info);
  }
  
  .content {
    flex: 1;
  }
  
  .title {
    font-size: 0.875rem;
    color: var(--color-muted);
    margin-bottom: 0.25rem;
  }

  .value {
    font-size: 1.5rem;
    font-weight: 600;
    color: var(--color-fg);
  }

  .subtitle {
    font-size: 0.75rem;
    color: var(--color-muted);
    margin-top: 0.25rem;
  }

  .trend {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    margin-top: 0.5rem;
    font-size: 0.8rem;
    font-weight: 600;
    line-height: 1;
    transition: color 200ms;
  }

  .trend-icon {
    font-size: 0.85rem;
    line-height: 1;
  }

  .trend-value {
    font-size: 0.75rem;
    letter-spacing: 0.02em;
    color: inherit;
  }

  .trend-up {
    color: var(--color-success);
  }

  .trend-down {
    color: var(--color-danger);
  }

  .trend-neutral {
    color: var(--color-muted);
  }
</style>
