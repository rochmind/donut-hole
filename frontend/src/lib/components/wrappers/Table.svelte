<script lang="ts">
  let { headers = [], rows = [], children } = $props<{
    headers?: string[];
    rows?: Array<Array<string | number>>;
    children?: () => unknown;
  }>();
</script>

<div class="ui-table-wrap">
  {#if children}
    {@render children()}
  {:else}
    <table class="ui-table">
      <thead>
        <tr>
          {#each headers as header}
            <th>{header}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each rows as row}
          <tr>
            {#each row as cell}
              <td>{cell}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </table>
  {/if}
</div>

<style>
  .ui-table-wrap {
    overflow-x: auto;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
  }

  .ui-table {
    width: 100%;
    border-collapse: collapse;
  }

  th,
  td {
    text-align: left;
    padding: 0.75rem;
    border-bottom: 1px solid var(--color-border);
    color: var(--color-fg);
  }

  tbody tr:last-child td {
    border-bottom: none;
  }

  th {
    color: var(--color-muted);
    font-weight: 600;
  }
</style>
