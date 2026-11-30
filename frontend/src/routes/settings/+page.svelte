<script lang="ts">
  import { api } from '$lib/api/client';
  import ThemeToggle from '$lib/components/ThemeToggle.svelte';

  interface Config {
    pihole_url: string;
    pihole_has_password?: boolean;
    pihole_url_2?: string;
    pihole_has_password_2?: boolean;
    pihole_poll_interval: number;
    pihole_polling_paused?: boolean;
    openai_api_key: string | null;
    anthropic_api_key: string | null;
    ollama_base_url: string;
    ollama_model?: string;
    embedding_provider: string;
    embedding_model: string;
    vector_similarity_threshold: number;
  }

  interface AutoRule { category: string; min_confidence: number; action: 'block' | 'approve'; is_active: boolean; }
  let config: Config | null = $state(null);
  let piholeUrl1 = $state(''); let piholePass1 = $state('');
  let piholeUrl2 = $state(''); let piholePass2 = $state('');
  let pollingPaused = $state(false);
  let savingPihole = $state(false); let piholeMsg = $state('');
  let ollamaBaseUrl = $state(''); let ollamaModel = $state(''); let embeddingModel = $state('');
  let savingOllama = $state(false); let ollamaMsg = $state('');
  let rules: AutoRule[] = $state([]); let statusMsg = $state(''); let applying = $state(false);

  const authHeaders = () => ({ 'Content-Type': 'application/json', ...(api.getToken() ? { Authorization: `Bearer ${api.getToken()}` } : {}) });

  async function savePiholeConfig() {
    savingPihole = true; piholeMsg = 'Saving...';
    try {
      const u = await api.updatePiholeConfig({
        pihole_url: piholeUrl1,
        pihole_password: piholePass1 || null,
        pihole_url_2: piholeUrl2,
        pihole_password_2: piholePass2 || null,
        pihole_polling_paused: pollingPaused
      });
      if (config) Object.assign(config, u);
      piholeUrl1 = u.pihole_url || '';
      piholeUrl2 = u.pihole_url_2 || '';
      piholePass1 = ''; piholePass2 = '';
      piholeMsg = 'Saved Pi-hole settings.';
    } catch {
      piholeMsg = 'Failed to save.';
    } finally {
      savingPihole = false;
    }
  }

  async function saveOllamaConfig() {
    savingOllama = true; ollamaMsg = 'Saving...';
    try {
      const u = await api.updateOllamaConfig({
        ollama_base_url: ollamaBaseUrl,
        ollama_model: ollamaModel,
        embedding_model: embeddingModel
      });
      if (config) Object.assign(config, u);
      ollamaBaseUrl = u.ollama_base_url || '';
      ollamaModel = u.ollama_model || '';
      embeddingModel = u.embedding_model || '';
      ollamaMsg = 'Saved Ollama settings.';
    } catch {
      ollamaMsg = 'Failed to save.';
    } finally {
      savingOllama = false;
    }
  }

  async function saveRule(rule: AutoRule) {
    statusMsg = `Saving ${rule.category}...`;
    const res = await fetch(`/api/v1/decisions/rules/${encodeURIComponent(rule.category)}`, { method: 'PUT', headers: authHeaders(), body: JSON.stringify({ min_confidence: Number(rule.min_confidence), action: rule.action, is_active: rule.is_active }) });
    statusMsg = res.ok ? `Saved ${rule.category}.` : `Failed to save ${rule.category}.`;
  }

  async function applyRulesNow() {
    applying = true; statusMsg = 'Applying rules...';
    const res = await fetch('/api/v1/decisions/rules/apply', { method: 'POST', headers: authHeaders() });
    if (res.ok) { const d = await res.json(); statusMsg = `Applied to ${d.applied} pending domains.`; }
    applying = false;
  }
  let loading = $state(true);
  let initialLoad = $state(false);

  $effect(() => {
    if (initialLoad) return;

    initialLoad = true;

    (async () => {
      try {
        config = await api.getConfig();
        if (config) {
          piholeUrl1 = config.pihole_url || '';
          piholeUrl2 = config.pihole_url_2 || '';
          pollingPaused = Boolean(config.pihole_polling_paused);
          ollamaBaseUrl = config.ollama_base_url || '';
          ollamaModel = config.ollama_model || 'qwen2.5:1.5b';
          embeddingModel = config.embedding_model || 'all-minilm:33m';
        }
        const rRes = await fetch('/api/v1/decisions/rules', { headers: authHeaders() });
        if (rRes.ok) rules = await rRes.json();
      } catch (e) {
        console.error('Failed to load config:', e);
      } finally {
        loading = false;
      }
    })();
  });
</script>

<svelte:head>
  <title>Donut-Hole · Settings</title>
  <meta
    name="description"
    content="Configure Pi-hole, LLM providers, and thresholds inside Donut-Hole."
  />
</svelte:head>

<div class="page">
  <h1>Settings</h1>
  
  {#if loading}
    <p>Loading...</p>
  {:else if config}
<div class="section"><div class="section-header"><h2>Auto-Decision Rules</h2><button class="btn" onclick={applyRulesNow} disabled={applying}>{applying ? 'Applying...' : 'Run Rules Now'}</button></div>{#if statusMsg}<p class="status">{statusMsg}</p>{/if}<div class="rules-list">{#each rules as rule}
<div class="rule-row"><label class="toggle"><input type="checkbox" bind:checked={rule.is_active} onchange={() => saveRule(rule)} /><strong>{rule.category}</strong></label><select bind:value={rule.action} onchange={() => saveRule(rule)}><option value="block">Block</option><option value="approve">Allow</option></select><div class="conf-group"><span>Min %</span><input class="conf-input" type="number" min="0" max="100" bind:value={rule.min_confidence} onchange={() => saveRule(rule)} /></div></div>
{/each}</div></div>
<div class="section"><div class="section-header"><h2>Pi-hole Configuration (Primary & Secondary)</h2><button class="btn" onclick={savePiholeConfig} disabled={savingPihole}>{savingPihole ? 'Saving...' : 'Save Pi-hole Settings'}</button></div>{#if piholeMsg}<p class="status">{piholeMsg}</p>{/if}<div class="field"><label for="ph1">Pi-hole #1 URL</label><input id="ph1" type="text" bind:value={piholeUrl1} /></div><div class="field"><label for="ph1p">Pi-hole #1 Password</label><input id="ph1p" type="password" placeholder="Leave blank to keep existing" bind:value={piholePass1} /></div><div class="field"><label for="ph2">Pi-hole #2 URL (Optional)</label><input id="ph2" type="text" placeholder="http://192.168.50.3:80" bind:value={piholeUrl2} /></div><div class="field"><label for="ph2p">Pi-hole #2 Password (Optional)</label><input id="ph2p" type="password" placeholder="Leave blank to keep or use #1" bind:value={piholePass2} /></div><div class="field"><label for="poll">Poll Interval</label><input id="poll" type="text" value={`${config.pihole_poll_interval} seconds`} disabled /></div>
<div class="field">
  <label class="toggle" style="display:flex;align-items:center;gap:0.5rem;cursor:pointer;" for="poll-pause">
    <input id="poll-pause" type="checkbox" style="width:auto;" bind:checked={pollingPaused} />
    <span>Pause Scheduled Pi-hole Polling (manual scans still work)</span>
  </label>
</div></div>
<div class="section">
  <div class="section-header"><h2>Display Theme</h2></div>
  <div class="settings-theme-wrap"><ThemeToggle /></div>
</div>
<div class="section"><div class="section-header"><h2>Ollama & Embedding Configuration</h2><button class="btn" onclick={saveOllamaConfig} disabled={savingOllama}>{savingOllama ? 'Saving...' : 'Save Ollama Settings'}</button></div>{#if ollamaMsg}<p class="status">{ollamaMsg}</p>{/if}<div class="field"><label for="ol-url">Ollama Base URL</label><input id="ol-url" type="text" bind:value={ollamaBaseUrl} /></div><div class="field"><label for="ol-mod">Classification Model</label><input id="ol-mod" type="text" bind:value={ollamaModel} /></div><div class="field"><label for="em-mod">Embedding Model</label><input id="em-mod" type="text" bind:value={embeddingModel} /></div><div class="field"><label for="sim">Similarity Threshold</label><input id="sim" type="text" value={config.vector_similarity_threshold} disabled /></div></div>
  {:else}
    <p>Failed to load configuration</p>
  {/if}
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
  
  h2 {
    font-size: 1rem;
    font-weight: 600;
    margin-bottom: 1rem;
  }
  
  .field {
    margin-bottom: 1rem;
  }
  
  label {
    display: block;
    margin-bottom: 0.375rem;
    font-size: 0.875rem;
    font-weight: 500;
    color: var(--color-fg);
  }

  input {
    width: 100%;
    max-width: 400px;
    padding: 0.625rem;
    border: 1px solid var(--color-border-strong);
    background: var(--color-surface-muted);
    color: var(--color-fg);
    border-radius: 4px;
    font-size: 1rem;
  }
  

  .section-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; gap: 0.75rem; flex-wrap: wrap; }
  .status { font-size: 0.875rem; margin-bottom: 0.75rem; color: var(--color-muted); }
  .rules-list { display: flex; flex-direction: column; gap: 0.5rem; }
  .rule-row { display: flex; align-items: center; gap: 1rem; flex-wrap: wrap; padding: 0.5rem 0.75rem; border: 1px solid var(--color-border); border-radius: 6px; }
  .toggle { display: flex; align-items: center; gap: 0.5rem; min-width: 140px; margin: 0; cursor: pointer; }
  .toggle input { width: auto; }
  select, .conf-input { padding: 0.375rem 0.5rem; border: 1px solid var(--color-border-strong); background: var(--color-surface-muted); color: var(--color-fg); border-radius: 4px; }
  .conf-group { display: flex; align-items: center; gap: 0.4rem; font-size: 0.875rem; }
  .conf-input { width: 72px; }
  .btn { padding: 0.45rem 0.85rem; border-radius: 6px; border: 1px solid var(--color-border-strong); background: var(--color-surface-muted); color: var(--color-fg); font-size: 0.875rem; cursor: pointer; }

  @media (max-width: 768px) {
    .section {
      padding: 1rem;
    }
    .section-header {
      flex-direction: column;
      align-items: stretch;
    }
    .section-header .btn {
      width: 100%;
      text-align: center;
    }
    .rule-row {
      justify-content: space-between;
      gap: 0.6rem;
    }
    .toggle {
      min-width: 100%;
    }
    input {
      max-width: 100%;
    }
  }

  @media (max-width: 480px) {
    .page {
      padding: 0.9rem !important;
      padding-bottom: 5.5rem !important;
    }
    .section {
      padding: 0.9rem !important;
    }
    .rule-row {
      display: grid !important;
      grid-template-columns: 1fr 1fr !important;
      gap: 0.55rem !important;
      padding: 0.7rem !important;
    }
    .rule-row .toggle {
      grid-column: span 2;
      min-height: 36px;
      font-size: 0.95rem;
    }
    .rule-row select {
      width: 100% !important;
      min-height: 42px;
      font-size: 0.9rem;
    }
    .rule-row .conf-group {
      justify-content: flex-end;
      width: 100%;
    }
    .rule-row .conf-input {
      width: 78px !important;
      min-height: 42px;
      text-align: center;
    }
    .btn {
      min-height: 44px;
      font-size: 0.9rem;
    }
    input {
      min-height: 44px;
      font-size: 0.95rem;
    }
  }

  .settings-theme-wrap {
    max-width: 240px;
  }
  .settings-theme-wrap :global(.theme-menu) {
    bottom: auto;
    top: calc(100% + 0.35rem);
  }
  .settings-theme-wrap :global(.chevron) {
    transform: rotate(180deg);
  }
  .settings-theme-wrap :global(.chevron.rotated) {
    transform: rotate(0deg);
  }
</style>
