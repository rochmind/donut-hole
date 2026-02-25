<script lang="ts">
  import { Progress as ArkProgress } from '@ark-ui/svelte/progress';

  let { value = 0, label = 'Progress' } = $props<{
    value?: number;
    label?: string;
  }>();
</script>

<div class="ui-progress-root">
  <ArkProgress.Root {value}>
    <div class="ui-progress-header">
      <ArkProgress.Label>{label}</ArkProgress.Label>
      <ArkProgress.ValueText />
    </div>
    <ArkProgress.Track>
      <ArkProgress.Range />
    </ArkProgress.Track>
  </ArkProgress.Root>
 </div>

<style>
  .ui-progress-root {
    width: 100%;
    display: grid;
    gap: 0.4rem;
  }

  .ui-progress-header {
    display: flex;
    justify-content: space-between;
    color: var(--color-fg);
    font-size: 0.875rem;
  }

  .ui-progress-root :global([data-scope='progress'][data-part='label']),
  .ui-progress-root :global([data-scope='progress'][data-part='value-text']) {
    color: var(--color-fg);
    font-size: 0.875rem;
  }

  .ui-progress-root :global([data-scope='progress'][data-part='track']) {
    width: 100%;
    height: 0.5rem;
    border-radius: 9999px;
    background: var(--color-border);
    overflow: hidden;
  }

  .ui-progress-root :global([data-scope='progress'][data-part='range']) {
    background: var(--color-primary);
    height: 100%;
  }
</style>
