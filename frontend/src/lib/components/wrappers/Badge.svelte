<script lang="ts">
  let { tone = 'neutral', children } = $props<{
    tone?: 'neutral' | 'info' | 'success' | 'warning' | 'danger';
    children?: () => unknown;
  }>();
</script>

<span class="ui-badge" data-tone={tone}>
  {@render children?.()}
</span>

<style>
  .ui-badge {
    display: inline-flex;
    align-items: center;
    border-radius: 9999px;
    padding: 0.125rem 0.625rem;
    border: 1px solid var(--color-border);
    font-size: 0.75rem;
    font-weight: 600;
    line-height: 1.4;
    color: var(--color-fg);
    background: color-mix(in srgb, var(--color-surface) 70%, var(--color-border));
  }

  .ui-badge[data-tone='info'] {
    color: var(--color-info);
    border-color: var(--color-info-border);
    background: var(--color-info-bg);
  }

  .ui-badge[data-tone='success'] {
    color: var(--color-success);
    border-color: var(--color-success-border);
    background: var(--color-success-bg);
  }

  .ui-badge[data-tone='warning'] {
    color: var(--color-warning);
    border-color: var(--color-warning-border);
    background: var(--color-warning-bg);
  }

  .ui-badge[data-tone='danger'] {
    color: var(--color-danger);
    border-color: var(--color-danger-border);
    background: var(--color-danger-bg);
  }
</style>
