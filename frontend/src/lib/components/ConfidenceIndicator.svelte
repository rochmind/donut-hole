<script lang="ts">
  import { UiProgress } from '$wrappers';

  const {
    value = 0,
    showLabel = true
  } = $props<{
    value?: number;
    showLabel?: boolean;
  }>();

  const clamped = $derived(Math.max(0, Math.min(100, value)));
  const label = $derived(clamped >= 80 ? 'High' : clamped >= 60 ? 'Medium' : 'Low');
  const tone = $derived(clamped >= 80 ? 'high' : clamped >= 60 ? 'medium' : 'low');
</script>

<div class="confidence-indicator" data-tone={tone} aria-label="Confidence indicator">
  <UiProgress value={clamped} label="Confidence" />
  {#if showLabel}
    <span class="label" aria-label={`Confidence ${clamped} percent ${label}`}>{clamped}% ({label})</span>
  {/if}
</div>

<style>
  .confidence-indicator {
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }
  
  .label {
    font-size: 0.75rem;
    font-weight: 500;
  }

  .confidence-indicator[data-tone='high'] :global([data-scope='progress'][data-part='range']) {
    background: var(--color-success);
  }

  .confidence-indicator[data-tone='medium'] :global([data-scope='progress'][data-part='range']) {
    background: var(--color-warning);
  }

  .confidence-indicator[data-tone='low'] :global([data-scope='progress'][data-part='range']) {
    background: var(--color-danger);
  }

  .confidence-indicator[data-tone='high'] .label {
    color: var(--color-success);
  }

  .confidence-indicator[data-tone='medium'] .label {
    color: var(--color-warning);
  }

  .confidence-indicator[data-tone='low'] .label {
    color: var(--color-danger);
  }
</style>
