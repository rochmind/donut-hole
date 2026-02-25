<script lang="ts">
  import { goto } from '$app/navigation';
  import { auth } from '$lib/stores/auth';
  
  let username = $state('');
  let password = $state('');
  let error = $state('');
  let loading = $state(false);
  
  async function handleSubmit(event?: SubmitEvent) {
    event?.preventDefault();
    error = '';
    loading = true;
    
    try {
      await auth.login(username, password);
      await goto('/');
    } catch (e) {
      error = 'Invalid username or password';
    } finally {
      loading = false;
    }
  }
</script>

<svelte:head>
  <title>Donut-Hole · Login</title>
  <meta name="description" content="Sign in to Donut-Hole to manage domain filtering and costs." />
</svelte:head>

<div class="login-page">
  <div class="login-card">
    <div class="login-brand">
      <span class="donut-icon" aria-hidden="true"></span>
      <div>
        <h1>Donut-Hole</h1>
        <p class="subtitle">AI-enhanced Pi-hole domain classifier</p>
      </div>
    </div>
    
    <form onsubmit={handleSubmit}>
      {#if error}
        <div class="error">{error}</div>
      {/if}
      
      <div class="field">
        <label for="username">Username</label>
        <input 
          type="text" 
          id="username" 
          name="username"
          bind:value={username}
          required
          disabled={loading}
        />
      </div>
      
      <div class="field">
        <label for="password">Password</label>
        <input 
          type="password" 
          id="password" 
          name="password"
          bind:value={password}
          required
          disabled={loading}
        />
      </div>
      
      <button type="submit" disabled={loading}>
        {loading ? 'Signing in...' : 'Sign In'}
      </button>
    </form>
  </div>
</div>

<style>
  .login-page {
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #f3f4f6;
  }
  
  .login-card {
    background: white;
    padding: 2rem;
    border-radius: 8px;
    box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
    width: 100%;
    max-width: 400px;
  }
  
  .login-brand {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    justify-content: center;
    margin-bottom: 1.5rem;
  }

  .login-brand h1 {
    margin: 0;
    font-size: 1.75rem;
    color: #111827;
  }

  .subtitle {
    margin: 0;
    color: #6b7280;
  }
  
  .error {
    background: #fee2e2;
    color: #dc2626;
    padding: 0.75rem;
    border-radius: 4px;
    margin-bottom: 1rem;
    font-size: 0.875rem;
  }
  
  .field {
    margin-bottom: 1rem;
  }
  
  label {
    display: block;
    margin-bottom: 0.375rem;
    font-size: 0.875rem;
    font-weight: 500;
    color: #374151;
  }
  
  input {
    width: 100%;
    padding: 0.625rem;
    border: 1px solid #d1d5db;
    border-radius: 4px;
    font-size: 1rem;
  }
  
  input:focus {
    outline: none;
    border-color: #3b82f6;
    box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
  }
  
  button {
    width: 100%;
    padding: 0.75rem;
    background: #3b82f6;
    color: white;
    border: none;
    border-radius: 4px;
    font-size: 1rem;
    font-weight: 500;
    cursor: pointer;
    margin-top: 0.5rem;
  }
  
  button:hover:not(:disabled) {
    background: #2563eb;
  }
  
  button:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
</style>
