<script lang="ts">
  import { Toaster } from '@ark-ui/svelte/toast';

  let { toaster } = $props<{ toaster: unknown }>();
</script>

<Toaster toaster={toaster}>
  {#snippet children(snack: any)}
    <div class="snackbar" role="status" aria-live="polite">
      <span class="snackbar-message">{snack().description}</span>
    </div>
  {/snippet}
</Toaster>

<style>
  .snackbar {
    position: fixed;
    bottom: 1.5rem;
    left: 50%;
    transform: translateX(-50%) translateY(12px);
    
    display: flex;
    align-items: center;
    gap: 0.5rem;
    
    padding: 0.625rem 1rem;
    min-width: 0;
    max-width: min(32rem, calc(100vw - 2rem));
    
    background: var(--color-surface);
    border: 1px solid var(--color-border);
    border-radius: 9999px;
    box-shadow: 0 4px 12px rgb(0 0 0 / 0.08);
    
    color: var(--color-fg);
    font-size: 0.8125rem;
    font-weight: 500;
    line-height: 1.25rem;
    
    opacity: 0;
    transition: transform 200ms ease-out, opacity 150ms ease-out;
    z-index: 70;
  }

  /* Open state - visible */
  :global([data-scope='toast'][data-part='item'][data-state='open']) .snackbar,
  :global([data-scope='toast'][data-part='root'][data-state='open']) .snackbar {
    transform: translateX(-50%) translateY(0);
    opacity: 1;
  }

  /* Closed state - hidden */
  :global([data-scope='toast'][data-part='item'][data-state='closed']) .snackbar,
  :global([data-scope='toast'][data-part='root'][data-state='closed']) .snackbar {
    transform: translateX(-50%) translateY(12px);
    opacity: 0;
  }

  .snackbar-message {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Reduced motion support */
  @media (prefers-reduced-motion: reduce) {
    .snackbar {
      transition: opacity 150ms ease;
      transform: translateX(-50%) !important;
    }

    :global([data-scope='toast'][data-part='item'][data-state='open']) .snackbar,
    :global([data-scope='toast'][data-part='root'][data-state='open']) .snackbar {
      opacity: 1;
    }

    :global([data-scope='toast'][data-part='item'][data-state='closed']) .snackbar,
    :global([data-scope='toast'][data-part='root'][data-state='closed']) .snackbar {
      opacity: 0;
    }
  }
</style>
