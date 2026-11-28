<script lang="ts">
  import { api } from '$lib/api/client';
  import { browser } from '$app/environment';
  import { show, snackbar } from '$lib/utils/toast';
  import Download from 'lucide-svelte/icons/download';
  import Loader2 from 'lucide-svelte/icons/loader-2';
  
  let scheduledExports: any[] = $state([]);
  let loading = $state(true);
  let exporting = $state(false);
  let initialLoad = $state(false);
  const gravityPath = '/gravity';
  let gravityUrl = $state(gravityPath);
  let gravityHost = $state('gravity feed');

  if (browser) {
    const resolved = new URL(gravityPath, window.location.origin);
    gravityUrl = resolved.toString();
    gravityHost = resolved.host;
  }

  $effect(() => {
    if (initialLoad) return;

    initialLoad = true;
    loadScheduledExports();
  });
  
  async function loadScheduledExports() {
    try {
      scheduledExports = await api.getScheduledExports();
    } catch (e) {
      console.error('Failed to load scheduled exports:', e);
    } finally {
      loading = false;
    }
  }

  async function createExport() {
    exporting = true;
    snackbar('Generating blocklist...');
    try {
      const result = await api.createExport('hosts');
      
      // Extract export ID from the response or download URL
      const exportId = result.export_id || result.id || extractExportId(result.download_url);
      if (!exportId) {
        throw new Error('No export ID returned from server');
      }

      // Download using authenticated API client
      const { blob, filename } = await api.downloadExport(exportId);
      
      // Trigger browser download
      const link = document.createElement('a');
      const objectUrl = URL.createObjectURL(blob);
      link.href = objectUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(objectUrl);

      show('Blocklist downloaded successfully', 'success');
    } catch (e) {
      console.error('Failed to create export:', e);
      show('Unable to generate blocklist: ' + (e instanceof Error ? e.message : String(e)), 'error');
    } finally {
      exporting = false;
    }
  }

  /**
   * Extract export ID from a download URL like /api/v1/export/download/{id}
   */
  function extractExportId(url: string | undefined): string | null {
    if (!url) return null;
    const match = /\/export\/download\/([^/?#]+)/.exec(url);
    return match ? match[1] : null;
  }

  let copiedGravity = $state(false);

  async function copyGravityUrl() {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(gravityUrl);
      } else {
        const ta = document.createElement('textarea');
        ta.value = gravityUrl;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.left = '-9999px';
        document.body.appendChild(ta);
        ta.focus();
        ta.select();
        const ok = document.execCommand('copy');
        ta.remove();
        if (!ok) throw new Error('execCommand copy failed');
      }
      copiedGravity = true;
      setTimeout(() => (copiedGravity = false), 2000);
      show('Gravity link copied to clipboard', 'success');
    } catch (e) {
      console.error('Failed to copy gravity URL:', e);
      show('Unable to copy the gravity link', 'error');
    }
  }
</script>

<svelte:head>
  <title>Donut-Hole · Exports</title>
  <meta
    name="description"
    content="Generate host export files and schedule exports from Donut-Hole."
  />
</svelte:head>

  <div class="page">
    <h1>Export</h1>
    
    <div class="section">
      <h2>Generate Blocklist</h2>
      <p>Create a hosts file with all blocked domains for use with Pi-hole.</p>
      <button class="btn btn-primary" onclick={createExport} disabled={exporting}>
        {#if exporting}
          <Loader2 size={16} class="spin" aria-hidden="true" /> Generating...
        {:else}
          <Download size={16} aria-hidden="true" /> Generate Hosts File
        {/if}
      </button>
    </div>

    <div class="section gravity-section">
      <div class="section-heading">
        <h2>Gravity Feed</h2>
        <p>Add this link in Pi-hole (Settings → DNS → Adlists) or via Group Management → Adlists.</p>
      </div>
      <p class="gravity-callout">
        Use <strong>{gravityHost}</strong> as your Donut-Hole gravity source. It keeps the blocklist up to date automatically.
      </p>
      <div class="gravity-link-row">
        <input type="text" readonly value={gravityUrl} onclick={(e) => (e.currentTarget as HTMLInputElement).select()} />
        <button
          class="btn btn-outline copy-btn"
          type="button"
          aria-label="Copy gravity link"
          onclick={copyGravityUrl}
        >
          {#if copiedGravity}
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#16a34a" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <polyline points="20 6 9 17 4 12"/>
            </svg>
          {:else}
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <rect width="14" height="14" x="8" y="8" rx="2" ry="2"/>
            <path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>
          </svg>
          {/if}
        </button>
      </div>
      <div class="gravity-instructions">
        <p><strong>Step 1:</strong> Paste the URL above into Pi-hole’s Adlist field.</p>
        <p><strong>Step 2:</strong> Save and click “Update Gravity” (or wait for the next scheduled run).</p>
      </div>
    </div>
    
    <div class="section">
      <h2>Scheduled Exports</h2>
      {#if loading}
      <p>Loading...</p>
    {:else if scheduledExports.length === 0}
      <p class="info">No scheduled exports configured.</p>
    {:else}
      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Schedule</th>
            <th>Format</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {#each scheduledExports as exp}
            <tr>
              <td>{exp.name}</td>
              <td>{exp.schedule_cron}</td>
              <td>{exp.format}</td>
              <td>{exp.is_active ? 'Active' : 'Inactive'}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}
  </div>
</div>

<style>
  .page {
    padding: 1.5rem;
  }
  
  h1 {
    font-size: 1.5rem;
    font-weight: 600;
    margin-bottom: 1.5rem;
  }
  
  .section {
    background: var(--color-surface);
    padding: 1.25rem;
    border-radius: 8px;
    border: 1px solid var(--color-border);
    margin-bottom: 1rem;
  }
  
  .gravity-section {
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }

  .section-heading h2 {
    margin-bottom: 0.25rem;
  }

  .section-heading p {
    margin: 0;
    font-size: 0.85rem;
    color: var(--color-muted);
  }

  .gravity-callout {
    margin: 0;
    font-size: 0.95rem;
    color: var(--color-fg);
  }

  .gravity-link-row {
    display: flex;
    gap: 0.5rem;
    align-items: center;
    flex-wrap: nowrap;
  }

  .gravity-link-row input {
    flex: 1;
    min-width: 0;
    padding: 0.65rem 0.75rem;
    border-radius: 4px;
    border: 1px solid var(--color-border);
    font-size: 0.9rem;
    font-family: monospace;
    background: var(--color-surface);
    color: var(--color-fg);
    max-width: 420px;
  }

  .btn-outline {
    padding: 0.55rem 1rem;
    border-radius: 4px;
    border: 1px solid var(--color-border);
    background: transparent;
    color: var(--color-fg);
    font-weight: 600;
  }

  .btn-outline:hover:not(:disabled) {
    border-color: var(--color-primary);
    color: var(--color-primary);
  }

  .copy-btn {
    padding: 0.5rem;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .gravity-instructions p {
    margin: 0;
    font-size: 0.85rem;
    color: var(--color-muted);
  }

  h2 {
    font-size: 1rem;
    font-weight: 600;
    margin-bottom: 0.5rem;
  }
  
  p {
    color: var(--color-muted);
    margin-bottom: 1rem;
  }

  .info {
    color: var(--color-muted);
    font-size: 0.875rem;
  }
  
  .btn {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.625rem 1.25rem;
    border: none;
    border-radius: 4px;
    font-weight: 500;
    cursor: pointer;
  }

  /* Spin animation for loading icons */
  :global(.spin) {
    animation: spin 0.8s linear infinite;
  }

  @keyframes spin {
    to { transform: rotate(360deg); }
  }

  @media (prefers-reduced-motion: reduce) {
    :global(.spin) {
      animation: none;
    }
  }
  
  .btn-primary {
    background: var(--color-primary);
    color: var(--color-on-primary);
  }

  .btn-primary:hover:not(:disabled) {
    background: var(--color-primary-strong);
  }
  
  .btn:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
  
  table {
    width: 100%;
    border-collapse: collapse;
  }
  
  th, td {
    padding: 0.75rem;
    text-align: left;
    border-bottom: 1px solid var(--color-border);
  }

  th {
    font-weight: 500;
    color: var(--color-muted);
    font-size: 0.875rem;
  }

  @media (max-width: 768px) {
    .header, .section-header, .controls, .actions {
      flex-direction: column !important;
      align-items: stretch !important;
      gap: 0.75rem !important;
    }
    button, select, input {
      max-width: 100% !important;
    }
  }
</style>
