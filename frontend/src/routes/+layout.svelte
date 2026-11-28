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
  import { env } from '$env/dynamic/public';
  import LayoutDashboard from 'lucide-svelte/icons/layout-dashboard';
  import Globe from 'lucide-svelte/icons/globe';
  import Download from 'lucide-svelte/icons/download';
  import Coins from 'lucide-svelte/icons/coins';
  import Settings from 'lucide-svelte/icons/settings';
  import LogOut from 'lucide-svelte/icons/log-out';
  import PanelLeftClose from 'lucide-svelte/icons/panel-left-close';
  import PanelLeftOpen from 'lucide-svelte/icons/panel-left-open';

  let { children } = $props();
  let mounted = $state(false);
  let authState = $state({ isAuthenticated: false, loading: true });
  let sidebarCollapsed = $state(false);

  $effect(() => {
    if (mounted || !browser) return;

    sidebarCollapsed = localStorage.getItem('sidebar_collapsed') === 'true';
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

  function toggleSidebar() {
    sidebarCollapsed = !sidebarCollapsed;
    if (browser) {
      localStorage.setItem('sidebar_collapsed', String(sidebarCollapsed));
    }
  }

  function focusMainContent() {
    if (!browser) return;
    document.getElementById('main-content')?.focus();
  }
</script>

<div class="app" class:sidebar-collapsed={sidebarCollapsed}>
  <a class="skip-link" href="#main-content" onclick={focusMainContent}>Skip to main content</a>
  {#if authState.isAuthenticated}
    <nav class="sidebar" aria-label="Primary navigation">
      <div class="sidebar-top">
        <a class="logo" href="/" aria-label="Go to dashboard" title="Donut-Hole">
          <span class="logo-icon" aria-hidden="true"></span>
          <span class="logo-text">Donut-Hole</span>
        </a>
        <button
          type="button"
          class="sidebar-collapse-btn"
          onclick={toggleSidebar}
          aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Minimize sidebar'}
          title={sidebarCollapsed ? 'Expand sidebar' : 'Minimize sidebar'}
        >
          {#if sidebarCollapsed}
            <PanelLeftOpen size={18} aria-hidden="true" />
          {:else}
            <PanelLeftClose size={18} aria-hidden="true" />
          {/if}
        </button>
      </div>
      <ul class="nav-links">
        <li><button title="Dashboard" onclick={() => window.location.href = '/'}><LayoutDashboard size={18} aria-hidden="true" /> <span class="nav-label">Dashboard</span></button></li>
        <li><button title="Domains" onclick={() => window.location.href = '/domains'}><Globe size={18} aria-hidden="true" /> <span class="nav-label">Domains</span></button></li>
        <li><button title="Export" onclick={() => window.location.href = '/export'}><Download size={18} aria-hidden="true" /> <span class="nav-label">Export</span></button></li>
        <li><button title="Costs" onclick={() => window.location.href = '/costs'}><Coins size={18} aria-hidden="true" /> <span class="nav-label">Costs</span></button></li>
        <li><button title="Settings" onclick={() => window.location.href = '/settings'}><Settings size={18} aria-hidden="true" /> <span class="nav-label">Settings</span></button></li>
      </ul>
      <div class="sidebar-footer">
        <button class="logout" title="Logout" onclick={() => auth.logout()}><LogOut size={18} aria-hidden="true" /> <span class="nav-label">Logout</span></button>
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
        <span class="version">v1.0.1</span>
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
