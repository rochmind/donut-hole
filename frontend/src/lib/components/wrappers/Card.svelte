<script lang="ts">
  let { title = '', children } = $props<{ title?: string; children?: () => unknown }>();
</script>

<section class="ui-card">
  {#if title}
    <h3 class="ui-card-title">{title}</h3>
  {/if}
  <div class="ui-card-body">
    {@render children?.()}
  </div>
</section>

<style>
  .ui-card {
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
    color: var(--color-fg);
    padding: 1rem;
  }

  .ui-card-title {
    font-size: 1rem;
    font-weight: 700;
    margin-bottom: 0.5rem;
  }
</style>
