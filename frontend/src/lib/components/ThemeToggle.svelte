<script lang="ts">
  import { browser } from '$app/environment';
  import { onDestroy, onMount } from 'svelte';
  import Monitor from 'lucide-svelte/icons/monitor';
  import Sun from 'lucide-svelte/icons/sun';
  import Moon from 'lucide-svelte/icons/moon';
  import Contrast from 'lucide-svelte/icons/contrast';
  import ChevronUp from 'lucide-svelte/icons/chevron-up';

  type ThemeMode = 'light' | 'dark' | 'system' | 'high-contrast';

  const STORAGE_KEY = 'theme-mode';
  const LEGACY_KEY = 'theme';
  const themeOptions: { value: ThemeMode; label: string; icon: typeof Monitor; description: string }[] = [
    { value: 'system', label: 'Auto', icon: Monitor, description: 'Follow OS color and contrast preferences' },
    { value: 'light', label: 'Light', icon: Sun, description: 'Bright surfaces with subtle accents' },
    { value: 'dark', label: 'Dark', icon: Moon, description: 'Deep graphite background with soft glow' },
    { value: 'high-contrast', label: 'Hi-Con', icon: Contrast, description: 'Bold colors, sharp borders, max readability' }
  ];
  const optionOrder = themeOptions.map((option) => option.value);

  let mode = $state<ThemeMode>('system');
  let open = $state(false);
  let containerEl: HTMLDivElement | null = null;
  let prefersColorSchemeDark = $state(false);
  let prefersContrastMore = $state(false);

  const activeOption = $derived(themeOptions.find((o) => o.value === mode) ?? themeOptions[0]);

  let colorQuery: MediaQueryList | null = null;
  let contrastQuery: MediaQueryList | null = null;
  let colorChangeHandler: ((event: MediaQueryListEvent) => void) | null = null;
  let contrastChangeHandler: ((event: MediaQueryListEvent) => void) | null = null;

  function normalizeStored(value: string | null): ThemeMode {
    const candidate = value?.toLowerCase();
    if (candidate === 'dark') return 'dark';
    if (candidate === 'light') return 'light';
    if (candidate === 'high-contrast') return 'high-contrast';
    if (candidate === 'system') return 'system';
    return 'system';
  }

  function applyThemeState() {
    if (!browser) return;
    const root = document.documentElement;
    const shouldUseDark =
      mode === 'dark' || mode === 'high-contrast' || (mode === 'system' && prefersColorSchemeDark);
    const shouldUseHighContrast =
      mode === 'high-contrast' || (mode === 'system' && prefersContrastMore);
    root.classList.toggle('dark', shouldUseDark);
    root.classList.toggle('high-contrast', shouldUseHighContrast);
    root.setAttribute('data-theme-mode', mode);
  }

  function persistMode(value: ThemeMode) {
    if (!browser) return;
    localStorage.setItem(STORAGE_KEY, value);
    localStorage.removeItem(LEGACY_KEY);
  }

  function setMode(next: ThemeMode, { persist = true, closeMenu = true }: { persist?: boolean; closeMenu?: boolean } = {}) {
    mode = next;
    applyThemeState();
    if (persist) {
      persistMode(next);
    }
    if (closeMenu) {
      open = false;
    }
  }

  export function toggle() {
    const currentIndex = optionOrder.indexOf(mode);
    const nextIndex = (currentIndex + 1) % optionOrder.length;
    setMode(optionOrder[nextIndex]);
  }

  function handleOutsideClick(event: MouseEvent) {
    if (open && containerEl && !containerEl.contains(event.target as Node)) {
      open = false;
    }
  }

  function handleWindowKeydown(event: KeyboardEvent) {
    if (open && event.key === 'Escape') {
      open = false;
    }
  }

  onMount(() => {
    if (!browser) return;
    colorQuery = window.matchMedia('(prefers-color-scheme: dark)');
    contrastQuery = window.matchMedia('(prefers-contrast: more)');
    prefersColorSchemeDark = colorQuery.matches;
    prefersContrastMore = contrastQuery.matches;
    colorChangeHandler = (event: MediaQueryListEvent) => {
      prefersColorSchemeDark = event.matches;
      if (mode === 'system') {
        applyThemeState();
      }
    };
    contrastChangeHandler = (event: MediaQueryListEvent) => {
      prefersContrastMore = event.matches;
      if (mode === 'system') {
        applyThemeState();
      }
    };
    colorQuery.addEventListener('change', colorChangeHandler);
    contrastQuery.addEventListener('change', contrastChangeHandler);
    document.addEventListener('click', handleOutsideClick);
    document.addEventListener('keydown', handleWindowKeydown);

    const stored = normalizeStored(
      localStorage.getItem(STORAGE_KEY) ?? localStorage.getItem(LEGACY_KEY)
    );
    setMode(stored, { persist: false, closeMenu: true });
    persistMode(stored);
  });

  onDestroy(() => {
    if (colorQuery && colorChangeHandler) {
      colorQuery.removeEventListener('change', colorChangeHandler);
    }
    if (contrastQuery && contrastChangeHandler) {
      contrastQuery.removeEventListener('change', contrastChangeHandler);
    }
    if (browser) {
      document.removeEventListener('click', handleOutsideClick);
      document.removeEventListener('keydown', handleWindowKeydown);
    }
  });
</script>

<div class="theme-dropdown" bind:this={containerEl}>
  <button
    type="button"
    class="theme-trigger" class:is-open={open}
    aria-haspopup="listbox"
    aria-expanded={open}
    aria-label={`Theme: ${activeOption.label}. Click to change theme.`}
    title={`Theme: ${activeOption.label}`}
    onclick={() => (open = !open)}
  >
    <activeOption.icon size={16} aria-hidden="true" />
    <span class="trigger-label">Theme: {activeOption.label}</span>
    <ChevronUp size={14} class="chevron {open ? 'rotated' : ''}" aria-hidden="true" />
  </button>

  {#if open}
    <div class="theme-menu" role="listbox" aria-label="Theme preference">
      {#each themeOptions as option (option.value)}
        <button
          type="button"
          role="option"
          class:active={mode === option.value}
          aria-selected={mode === option.value}
          title={option.description}
          onclick={() => setMode(option.value)}
        >
          <option.icon size={15} aria-hidden="true" />
          <span>{option.label}</span>
        </button>
      {/each}
    </div>
  {/if}
</div>

<style>
  .theme-dropdown {
    position: relative;
    width: 100%;
  }

  .theme-trigger {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 0.65rem;
    padding: 0.6rem 0.75rem;
    border-radius: var(--radius-md, 6px);
    border: 1px solid transparent;
    background: transparent;
    color: var(--color-fg);
    font: inherit;
    font-size: 0.85rem;
    font-weight: 500;
    cursor: pointer;
    transition: border-color 0.15s ease, background 0.15s ease;
  }

  .theme-trigger:hover {
    background: var(--color-surface-muted);
  }

  .theme-trigger.is-open {
    background: var(--color-surface-muted);
    border-color: var(--color-border);
  }

  .trigger-label {
    flex: 1;
    text-align: left;
    white-space: nowrap;
  }

  .theme-trigger :global(.chevron) {
    transition: transform 0.15s ease;
    opacity: 0.7;
  }

  .theme-trigger :global(.chevron.rotated) {
    transform: rotate(180deg);
  }

  .theme-menu {
    position: absolute;
    bottom: calc(100% + 0.35rem);
    left: 0;
    right: 0;
    min-width: 145px;
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 0.3rem;
    border-radius: var(--radius-md, 8px);
    border: 1px solid var(--color-border-strong, var(--color-border));
    background: var(--color-surface);
    box-shadow: 0 8px 20px rgba(0, 0, 0, 0.18);
    z-index: 60;
  }

  .theme-menu button {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    width: 100%;
    padding: 0.45rem 0.65rem;
    border: none;
    border-radius: calc(var(--radius-md, 6px) - 2px);
    background: transparent;
    color: var(--color-fg);
    font: inherit;
    font-size: 0.82rem;
    cursor: pointer;
    text-align: left;
  }

  .theme-menu button:hover {
    background: var(--color-surface-muted);
  }

  .theme-menu button.active {
    background: color-mix(in srgb, var(--color-primary) 14%, transparent);
    color: var(--color-primary);
    font-weight: 600;
  }

  :global(.app.sidebar-collapsed) .trigger-label,
  :global(.app.sidebar-collapsed) :global(.chevron) {
    display: none;
  }

  :global(.app.sidebar-collapsed) .theme-trigger {
    justify-content: center;
    padding: 0.6rem;
  }
</style>
