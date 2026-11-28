<script lang="ts">
  import '../app.css';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { auth } from '$lib/stores/auth';
  import { get } from 'svelte/store';
  import ThemeToggle from '$lib/components/ThemeToggle.svelte';
  import Toast from '$lib/components/wrappers/Toast.svelte';
  import Snackbar from '$lib/components/Snackbar.svelte';
  import { toaster, snackbarToaster } from '$lib/utils/toast';
  import { browser } from '$app/environment';
  import LayoutDashboard from 'lucide-svelte/icons/layout-dashboard';
  import Globe from 'lucide-svelte/icons/globe';
  import Download from 'lucide-svelte/icons/download';
  import Coins from 'lucide-svelte/icons/coins';
  import Settings from 'lucide-svelte/icons/settings';
  import LogOut from 'lucide-svelte/icons/log-out';

  let { children } = $props();
  let mounted = $state(false);
  let authState = $state({ isAuthenticated: false, loading: true });

  $effect(() => {
    if (mounted || !browser) return;

    auth.init();
    mounted = true;
  });

  $effect(() => {
    if (!browser || !mounted) return;
    
    // Subscribe to auth store changes
    const unsubscribe = auth.subscribe((state) => {
      authState = state;
    });
    
    return unsubscribe;
  });

  $effect(() => {
    if (
      browser &&
      mounted &&
      !authState.loading &&
      !authState.isAuthenticated &&
      page.url.pathname !== '/login'
    ) {
      goto('/login');
    }
  });

  function focusMainContent() {
    if (!browser) return;
    document.getElementById('main-content')?.focus();
  }
</script>

<div class="app">
  <a class="skip-link" href="#main-content" onclick={focusMainContent}>Skip to main content</a>
  {#if authState.isAuthenticated}
    <nav class="sidebar">
      <a class="logo" href="/" aria-label="Go to dashboard">
        <span class="logo-icon" aria-hidden="true"></span>
        <span class="logo-text">Donut-Hole</span>
      </a>
      <ul class="nav-links">
        <li><button onclick={() => window.location.href = '/'}><LayoutDashboard size={18} aria-hidden="true" /> Dashboard</button></li>
        <li><button onclick={() => window.location.href = '/domains'}><Globe size={18} aria-hidden="true" /> Domains</button></li>
        <li><button onclick={() => window.location.href = '/export'}><Download size={18} aria-hidden="true" /> Export</button></li>
        <li><button onclick={() => window.location.href = '/costs'}><Coins size={18} aria-hidden="true" /> Costs</button></li>
        <li><button onclick={() => window.location.href = '/settings'}><Settings size={18} aria-hidden="true" /> Settings</button></li>
      </ul>
      <div class="sidebar-footer">
        <button class="logout" onclick={() => auth.logout()}><LogOut size={18} aria-hidden="true" /> Logout</button>
      </div>
    </nav>
  {/if}
  
  <main id="main-content" tabindex="-1" class="main" class:full-width={!authState.isAuthenticated}>
    {#if authState.isAuthenticated}
      <header>
        <ThemeToggle />
      </header>
    {/if}
    {@render children()}
    
    <!-- Global notification mounts -->
    {#if authState.isAuthenticated}
      <Toast toaster={toaster} />
      <Snackbar toaster={snackbarToaster} />
    {/if}
    
    <footer class="app-footer">
      <div class="footer-brand">
        <span class="logo-icon" aria-hidden="true"></span>
        <span>Donut-Hole</span>
      </div>
      <div class="footer-meta">
        <span class="version">v1.0.0</span>
      </div>
    </footer>
  </main>
</div>

<style>
  .skip-link {
    position: absolute;
    top: 0;
    left: 0;
    padding: 0.5rem 1rem;
    background: var(--color-surface, #fff);
    color: var(--color-fg, #111827);
    transform: translateY(-100%);
    transition: transform 0.2s ease;
    z-index: 999;
  }

  .skip-link:focus-visible {
    transform: translateY(0);
    box-shadow: 0 0 0 3px var(--color-primary, #3b82f6);
  }

  @media (max-width: 768px) {
    :global(html), :global(body), :global(.app), :global(.main) {
      overflow-x: hidden;
      max-width: 100vw;
    }
    :global(.page), :global(.costs-page), :global(.export-page) {
      padding: 1rem !important;
      padding-bottom: 5.5rem !important;
      max-width: 100vw;
      overflow-x: hidden;
    }
    :global(.page table), :global(.costs-page table), :global(.export-page table) {
      display: block;
      width: 100%;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
    }
    :global(.page input:not([type="checkbox"]):not([type="radio"])), :global(.costs-page input), :global(.export-page input),
    :global(.page select),
    :global(.page textarea) {
      max-width: 100% !important;
      box-sizing: border-box;
    }
  }

  @media (max-width: 768px) {
    :global(.sidebar) {
      padding-bottom: env(safe-area-inset-bottom, 0px) !important;
    }
    :global(.page), :global(.costs-page), :global(.export-page) {
      padding-bottom: calc(5.5rem + env(safe-area-inset-bottom, 0px)) !important;
    }
    :global(input:not([type="checkbox"]):not([type="radio"])),
    :global(select),
    :global(textarea) {
      font-size: 16px !important;
    }
  }
</style>
