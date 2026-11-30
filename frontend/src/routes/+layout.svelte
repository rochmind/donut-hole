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

  let { children, data } = $props();
  const hostLabel = $derived((data?.hostLabel || env.PUBLIC_HOSTNAME || '').trim());
  const appVersion = $derived((env.PUBLIC_FRONTEND_VERSION || '1.0.1').replace(/^v/, ''));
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
        <a class="logo" href="/" aria-label="Go to dashboard" title={hostLabel ? `Donut-Hole (${hostLabel})` : 'Donut-Hole'}>
          <span class="logo-icon" aria-hidden="true"></span>
          <span class="logo-brand">
            <span class="logo-text">Donut-Hole</span>
            {#if hostLabel}
              <span class="host-pill">{hostLabel}</span>
            {/if}
            <span class="brand-version">v{appVersion}</span>
          </span>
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
        <li class="nav-divider" aria-hidden="true"></li>
        <li class="sidebar-theme"><ThemeToggle /></li>
        <li><button class="logout" title="Logout" onclick={() => auth.logout()}><LogOut size={18} aria-hidden="true" /> <span class="nav-label">Logout</span></button></li>
      </ul>
    </nav>
  {/if}
  
  <main id="main-content" tabindex="-1" class="main" class:full-width={!authState.isAuthenticated}>
    {@render children()}
    
    <!-- Global notification mounts -->
    {#if authState.isAuthenticated}
      <Toast toaster={toaster} />
      <Snackbar toaster={snackbarToaster} />
    {/if}
    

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

  .logo-icon {
    flex-shrink: 0;
  }
  .logo-brand {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.2rem;
    min-width: 0;
  }
  .host-pill {
    display: inline-flex;
    align-items: center;
    padding: 0.08rem 0.45rem;
    border-radius: 999px;
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: lowercase;
    background: color-mix(in srgb, var(--color-primary, #2563eb) 14%, transparent);
    color: var(--color-primary, #2563eb);
    border: 1px solid color-mix(in srgb, var(--color-primary, #2563eb) 30%, transparent);
    line-height: 1.2;
  }
  :global(.app.sidebar-collapsed) .logo-brand,
  :global(.app.sidebar-collapsed) .host-pill {
    display: none;
  }

  .sidebar-footer {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
  }
  .sidebar-theme {
    display: flex;
    align-items: center;
  }
  :global(.app.sidebar-collapsed) .sidebar-theme :global(.theme-label),
  :global(.app.sidebar-collapsed) .sidebar-theme :global(span) {
    display: none;
  }
  .app-footer {
    justify-content: flex-end;
  }
  .nav-divider {
    height: 1px;
    background: var(--color-border);
    margin: 0.4rem 0.25rem;
    list-style: none;
  }
  .sidebar-theme :global(.theme-menu) {
    bottom: auto;
    top: calc(100% + 0.35rem);
  }
  .sidebar-theme :global(.chevron) {
    transform: rotate(180deg);
  }
  .sidebar-theme :global(.chevron.rotated) {
    transform: rotate(0deg);
  }

  @media (max-width: 768px) {
    .sidebar-theme {
      display: flex;
      align-items: center;
    }
    .sidebar-theme :global(.trigger-label),
    .sidebar-theme :global(.chevron) {
      display: none;
    }
    .sidebar-theme :global(.theme-trigger) {
      padding: 0.45rem;
      justify-content: center;
    }
    .sidebar-theme :global(.theme-menu) {
      top: auto;
      bottom: calc(100% + 0.45rem);
      left: auto;
      right: 0;
    }
  }
  @media (max-width: 768px) {
    .nav-divider {
      display: none;
    }
  }

  .brand-version {
    font-size: 0.65rem;
    font-weight: 500;
    color: var(--color-muted);
    line-height: 1.1;
    padding-left: 0.1rem;
  }
</style>
