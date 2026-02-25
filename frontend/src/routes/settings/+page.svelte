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

  let config: Config | null = $state(null);
  let loading = $state(true);
  let initialLoad = $state(false);

  $effect(() => {
    if (initialLoad) return;

    initialLoad = true;

    (async () => {
      try {
        config = await api.getConfig();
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
  
</style>
