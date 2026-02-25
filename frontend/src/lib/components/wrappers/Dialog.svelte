<script lang="ts">
  import { Dialog as ArkDialog } from '@ark-ui/svelte/dialog';
  import { Portal } from '@ark-ui/svelte/portal';

  let {
    open = $bindable(false),
    title = 'Dialog',
    description = '',
    triggerLabel = 'Open',
    children
  } = $props<{
    open?: boolean;
    title?: string;
    description?: string;
    triggerLabel?: string;
    children?: () => unknown;
  }>();
</script>

<ArkDialog.Root bind:open>
  <ArkDialog.Trigger>{triggerLabel}</ArkDialog.Trigger>
  <Portal>
    <ArkDialog.Backdrop />
    <ArkDialog.Positioner>
      <ArkDialog.Content>
        <ArkDialog.Title>{title}</ArkDialog.Title>
        {#if description}
          <ArkDialog.Description>{description}</ArkDialog.Description>
        {/if}
        <div class="ui-dialog-body">{@render children?.()}</div>
        <ArkDialog.CloseTrigger>Close</ArkDialog.CloseTrigger>
      </ArkDialog.Content>
    </ArkDialog.Positioner>
  </Portal>
</ArkDialog.Root>

<style>
  :global([data-scope='dialog'][data-part='trigger']),
  :global([data-scope='dialog'][data-part='close-trigger']) {
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    background: var(--color-surface);
    color: var(--color-fg);
    padding: 0.5rem 0.75rem;
    cursor: pointer;
  }

  :global([data-scope='dialog'][data-part='backdrop']) {
    position: fixed;
    inset: 0;
    background: rgb(0 0 0 / 0.5);
  }

  :global([data-scope='dialog'][data-part='positioner']) {
    position: fixed;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 1rem;
  }

  :global([data-scope='dialog'][data-part='content']) {
    width: min(32rem, 100%);
    border-radius: var(--radius-lg);
    border: 1px solid var(--color-border);
    background: var(--color-surface);
    color: var(--color-fg);
    padding: 1rem;
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }

  :global([data-scope='dialog'][data-part='title']) {
    font-size: 1.125rem;
    font-weight: 700;
  }

  :global([data-scope='dialog'][data-part='description']) {
    color: var(--color-muted);
  }

  .ui-dialog-body {
    margin: 0.5rem 0;
  }

  :global([data-scope='dialog'][data-part='close-trigger']) {
    align-self: flex-end;
  }
</style>
