<script lang="ts">
  import { Toast as ArkToast, Toaster } from '@ark-ui/svelte/toast';
  import CircleCheck from 'lucide-svelte/icons/circle-check';
  import CircleAlert from 'lucide-svelte/icons/circle-alert';

  let { toaster } = $props<{ toaster: unknown }>();
</script>

<Toaster toaster={toaster}>
  {#snippet children(toast: any)}
    <ArkToast.Root data-type={toast().type}>
      <div class="toast-content">
        <span class="toast-icon" aria-hidden="true">
          {#if toast().type === 'success'}
            <CircleCheck size={18} />
          {:else if toast().type === 'error'}
            <CircleAlert size={18} />
          {/if}
        </span>
        <div class="toast-body">
          <ArkToast.Title>{toast().title}</ArkToast.Title>
          <ArkToast.Description>{toast().description}</ArkToast.Description>
        </div>
        <ArkToast.CloseTrigger aria-label="Dismiss notification">✕</ArkToast.CloseTrigger>
      </div>
    </ArkToast.Root>
  {/snippet}
</Toaster>

<style>
  :global([data-scope='toast'][data-part='root']) {
    min-width: 18rem;
    max-width: 24rem;
    border-radius: var(--radius-md);
    background: var(--color-surface);
    color: var(--color-fg);
    box-shadow: 0 8px 24px rgb(0 0 0 / 0.12);
    transition: transform 200ms cubic-bezier(0.4, 0, 0.2, 1), 
                opacity 200ms cubic-bezier(0.4, 0, 0.2, 1);
    transform: translateX(calc(100% + 1rem));
    opacity: 0;
    overflow: hidden;
  }

  :global([data-scope='toast'][data-part='root'][data-state='open']) {
    transform: translateX(0);
    opacity: 1;
  }

  :global([data-scope='toast'][data-part='root'][data-state='closed']) {
    transform: translateX(calc(100% + 1rem));
    opacity: 0;
  }

  /* Severity-based left accent border */
  :global([data-scope='toast'][data-part='root'][data-type='success']) {
    border-left: 4px solid var(--color-success, #22c55e);
    border-top: 1px solid var(--color-border);
    border-right: 1px solid var(--color-border);
    border-bottom: 1px solid var(--color-border);
  }

  :global([data-scope='toast'][data-part='root'][data-type='error']) {
    border-left: 4px solid var(--color-danger, #ef4444);
    border-top: 1px solid var(--color-border);
    border-right: 1px solid var(--color-border);
    border-bottom: 1px solid var(--color-border);
  }

  .toast-content {
    display: flex;
    align-items: flex-start;
    gap: 0.75rem;
    padding: 0.75rem;
  }

  .toast-icon {
    flex-shrink: 0;
    width: 1.125rem;
    height: 1.125rem;
    margin-top: 0.125rem;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  :global([data-type='success']) .toast-icon {
    color: var(--color-success, #22c55e);
  }

  :global([data-type='error']) .toast-icon {
    color: var(--color-danger, #ef4444);
  }

  .toast-body {
    flex: 1;
    min-width: 0;
  }

  :global([data-scope='toast'][data-part='title']) {
    font-weight: 600;
    font-size: 0.875rem;
    line-height: 1.25rem;
  }

  :global([data-scope='toast'][data-part='description']) {
    color: var(--color-muted);
    margin-top: 0.125rem;
    font-size: 0.8125rem;
    line-height: 1.25rem;
  }

  :global([data-scope='toast'][data-part='close-trigger']) {
    flex-shrink: 0;
    width: 1.5rem;
    height: 1.5rem;
    display: flex;
    align-items: center;
    justify-content: center;
    border: none;
    border-radius: var(--radius-sm);
    padding: 0;
    background: transparent;
    color: var(--color-muted);
    cursor: pointer;
    font-size: 0.875rem;
    transition: background 150ms ease, color 150ms ease;
  }

  :global([data-scope='toast'][data-part='close-trigger']:hover) {
    background: var(--color-border);
    color: var(--color-fg);
  }

  :global([data-scope='toast'][data-part='close-trigger']:focus-visible) {
    outline: 2px solid var(--color-primary, #3b82f6);
    outline-offset: 2px;
  }

  /* Reduced motion support */
  @media (prefers-reduced-motion: reduce) {
    :global([data-scope='toast'][data-part='root']) {
      transition: opacity 150ms ease;
      transform: none !important;
    }

    :global([data-scope='toast'][data-part='root'][data-state='open']) {
      opacity: 1;
    }

    :global([data-scope='toast'][data-part='root'][data-state='closed']) {
      opacity: 0;
    }
  }
</style>
