<script lang="ts">
  import { api } from '$lib/api/client';

  interface Config {
    pihole_url: string;
    pihole_poll_interval: number;
    openai_api_key: string | null;
    anthropic_api_key: string | null;
    ollama_base_url: string;
    embedding_provider: string;
    embedding_model: string;
    vector_similarity_threshold: number;
  }

  interface AutoRule {
    category: string;
    min_confidence: number;
    action: 'block' | 'approve';
    is_active: boolean;
  }

  let config: Config | null = $state(null);
  let rules: AutoRule[] = $state([]);
  let loading = $state(true);
  let initialLoad = $state(false);
  let statusMsg = $state('');
  let applying = $state(false);

  function authHeaders(): HeadersInit {
    const token = api.getToken();
    return {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    };
  }

  async function loadRules() {
    const res = await fetch('/api/v1/decisions/rules', { headers: authHeaders() });
    if (res.ok) rules = await res.json();
  }

  async function saveRule(rule: AutoRule) {
    statusMsg = `Saving ${rule.category}...`;
    const res = await fetch(`/api/v1/decisions/rules/${encodeURIComponent(rule.category)}`, {
      method: 'PUT',
      headers: authHeaders(),
      body: JSON.stringify({
        min_confidence: Number(rule.min_confidence),
        action: rule.action,
        is_active: rule.is_active,
      }),
    });
    statusMsg = res.ok ? `Saved ${rule.category} rule.` : `Failed to save ${rule.category}.`;
  }

  async function applyRulesNow() {
    applying = true;
    statusMsg = 'Applying rules to pending domains...';
    try {
      const res = await fetch('/api/v1/decisions/rules/apply', {
        method: 'POST',
        headers: authHeaders(),
      });
      if (res.ok) {
        const data = await res.json();
        statusMsg = `Applied auto-decisions to ${data.applied} pending domains.`;
      } else {
        statusMsg = 'Failed to apply auto-decisions.';
      }
    } finally {
      applying = false;
    }
  }

  $effect(() => {
    if (initialLoad) return;
    initialLoad = true;

    (async () => {
      try {
        config = await api.getConfig();
        await loadRules();
      } catch (e) {
        console.error('Failed to load settings:', e);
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
    <div class="section">
      <div class="section-header">
        <h2>Auto-Decision Rules</h2>
        <button class="btn" onclick={applyRulesNow} disabled={applying}>
          {applying ? 'Applying...' : 'Run Rules Now'}
        </button>
      </div>

      {#if statusMsg}
        <p class="status">{statusMsg}</p>
      {/if}

      {#if rules.length === 0}
        <p>No auto-decision rules configured.</p>
      {:else}
        <div class="rules-list">
          {#each rules as rule}
            <div class="rule-row">
              <label class="toggle">
                <input
                  type="checkbox"
                  bind:checked={rule.is_active}
                  onchange={() => saveRule(rule)}
                />
                <strong>{rule.category}</strong>
              </label>

              <select bind:value={rule.action} onchange={() => saveRule(rule)}>
                <option value="block">Block</option>
                <option value="approve">Allow</option>
              </select>

              <div class="conf-group">
                <span>Min %</span>
                <input
                  class="conf-input"
                  type="number"
                  min="0"
                  max="100"
                  bind:value={rule.min_confidence}
                  onchange={() => saveRule(rule)}
                />
              </div>
            </div>
          {/each}
        </div>
      {/if}
    </div>

    <div class="section">
      <h2>Pi-hole Configuration</h2>
      <div class="field">
        <label for="pihole-url">Pi-hole URL</label>
        <input id="pihole-url" type="text" value={config.pihole_url} disabled />
      </div>
      <div class="field">
        <label for="poll-interval">Poll Interval</label>
        <input id="poll-interval" type="text" value={`${config.pihole_poll_interval} seconds`} disabled />
      </div>
    </div>

    <div class="section">
      <h2>LLM Providers</h2>
      <div class="field">
        <label for="openai-api-key">OpenAI API Key</label>
        <input id="openai-api-key" type="text" value={config.openai_api_key || 'Not configured'} disabled />
      </div>
      <div class="field">
        <label for="anthropic-api-key">Anthropic API Key</label>
        <input id="anthropic-api-key" type="text" value={config.anthropic_api_key || 'Not configured'} disabled />
      </div>
      <div class="field">
        <label for="ollama-base-url">Ollama Base URL</label>
        <input id="ollama-base-url" type="text" value={config.ollama_base_url} disabled />
      </div>
    </div>

    <div class="section">
      <h2>Embedding Configuration</h2>
      <div class="field">
        <label for="embedding-provider">Provider</label>
        <input id="embedding-provider" type="text" value={config.embedding_provider} disabled />
      </div>
      <div class="field">
        <label for="embedding-model">Model</label>
        <input id="embedding-model" type="text" value={config.embedding_model} disabled />
      </div>
      <div class="field">
        <label for="similarity-threshold">Similarity Threshold</label>
        <input id="similarity-threshold" type="text" value={config.vector_similarity_threshold} disabled />
      </div>
    </div>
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

  .section-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 1rem;
  }

  h2 {
    font-size: 1rem;
    font-weight: 600;
    margin-bottom: 0;
  }

  .status {
    font-size: 0.875rem;
    margin-bottom: 0.75rem;
    color: var(--color-fg-muted, #888);
  }

  .rules-list {
    display: flex;
    flex-direction: column;
    gap: 0.625rem;
  }

  .rule-row {
    display: flex;
    align-items: center;
    gap: 1rem;
    flex-wrap: wrap;
    padding: 0.5rem 0.75rem;
    border: 1px solid var(--color-border);
    border-radius: 6px;
  }

  .toggle {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    min-width: 140px;
    margin: 0;
    cursor: pointer;
  }

  .toggle input {
    width: auto;
  }

  select, .conf-input {
    padding: 0.375rem 0.5rem;
    border: 1px solid var(--color-border-strong);
    background: var(--color-surface-muted);
    color: var(--color-fg);
    border-radius: 4px;
    font-size: 0.9rem;
  }

  .conf-group {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.875rem;
  }

  .conf-input {
    width: 72px;
  }

  .btn {
    padding: 0.45rem 0.85rem;
    border-radius: 6px;
    border: 1px solid var(--color-border-strong);
    background: var(--color-surface-muted);
    color: var(--color-fg);
    font-size: 0.875rem;
    font-weight: 500;
    cursor: pointer;
  }

  .field {
    margin-bottom: 1rem;
    margin-top: 0.75rem;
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
</style>
