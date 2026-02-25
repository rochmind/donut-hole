<script lang="ts">
  import { Switch as ArkSwitch } from '@ark-ui/svelte/switch';

  let {
    checked = $bindable(false),
    disabled = false,
    label = 'Toggle'
  } = $props<{
    checked?: boolean;
    disabled?: boolean;
    label?: string;
  }>();
</script>

<div class="ui-switch-root">
  <ArkSwitch.Root bind:checked {disabled}>
    <ArkSwitch.HiddenInput />
    <ArkSwitch.Control>
      <ArkSwitch.Thumb />
    </ArkSwitch.Control>
    <ArkSwitch.Label>{label}</ArkSwitch.Label>
  </ArkSwitch.Root>
</div>

<style>
  .ui-switch-root :global([data-scope='switch'][data-part='root']) {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
  }

  .ui-switch-root :global([data-scope='switch'][data-part='control']) {
    width: 2.5rem;
    height: 1.5rem;
    border-radius: 9999px;
    background: var(--color-border);
    border: 1px solid var(--color-border);
    padding: 0.125rem;
    transition: background 0.2s ease;
  }

  .ui-switch-root :global([data-scope='switch'][data-part='control'][data-state='checked']) {
    background: var(--color-primary);
    border-color: var(--color-primary);
  }

  .ui-switch-root :global([data-scope='switch'][data-part='thumb']) {
    width: 1rem;
    height: 1rem;
    border-radius: 50%;
    background: var(--color-surface);
    transition: transform 0.2s ease;
  }

  .ui-switch-root :global([data-scope='switch'][data-part='thumb'][data-state='checked']) {
    transform: translateX(1rem);
  }

  .ui-switch-root :global([data-scope='switch'][data-part='label']) {
    color: var(--color-fg);
    font-size: 0.875rem;
  }
</style>
