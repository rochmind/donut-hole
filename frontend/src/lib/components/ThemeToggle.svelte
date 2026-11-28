<script lang="ts">
  import { browser } from '$app/environment';
  import { onDestroy, onMount } from 'svelte';
  import Monitor from 'lucide-svelte/icons/monitor';
  import Sun from 'lucide-svelte/icons/sun';
  import Moon from 'lucide-svelte/icons/moon';
  import Contrast from 'lucide-svelte/icons/contrast';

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
  let prefersColorSchemeDark = $state(false);
  let prefersContrastMore = $state(false);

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

  function setMode(next: ThemeMode, { persist = true }: { persist?: boolean } = {}) {
    mode = next;
    applyThemeState();
    if (persist) {
      persistMode(next);
    }
  }

  export function toggle() {
    const currentIndex = optionOrder.indexOf(mode);
    const nextIndex = (currentIndex + 1) % optionOrder.length;
    setMode(optionOrder[nextIndex]);
  }

  function handleKeydown(event: KeyboardEvent, option: ThemeMode) {
    const currentIndex = optionOrder.indexOf(option);
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') {
      event.preventDefault();
      const next = optionOrder[(currentIndex + 1) % optionOrder.length];
      (event.currentTarget as HTMLElement).focus();
      setMode(next);
    }
    if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
      event.preventDefault();
      const prev = optionOrder[(currentIndex - 1 + optionOrder.length) % optionOrder.length];
      (event.currentTarget as HTMLElement).focus();
      setMode(prev);
    }
    if (event.key === 'Enter' || event.key === ' ' || event.key === 'Spacebar') {
      event.preventDefault();
      setMode(option);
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

    const stored = normalizeStored(
      localStorage.getItem(STORAGE_KEY) ?? localStorage.getItem(LEGACY_KEY)
    );
    setMode(stored, { persist: false });
    persistMode(stored);
  });

  onDestroy(() => {
    if (colorQuery && colorChangeHandler) {
      colorQuery.removeEventListener('change', colorChangeHandler);
    }
    if (contrastQuery && contrastChangeHandler) {
      contrastQuery.removeEventListener('change', contrastChangeHandler);
    }
  });
</script>

<fieldset class="theme-toggle" role="radiogroup" aria-label="Theme preference">
  {#each themeOptions as option (option.value)}
    <button
      type="button"
      role="radio"
      class:active={mode === option.value}
      aria-checked={mode === option.value}
      aria-label={`${option.label} mode: ${option.description}`}
      title={option.description}
      onclick={() => setMode(option.value)}
      onkeydown={(event: KeyboardEvent) => handleKeydown(event, option.value)}
    >
      <option.icon size={14} aria-hidden="true" />
      <span class="label">{option.label}</span>
    </button>
  {/each}
</fieldset>

<style>
  :global(.theme-toggle) {
    border: none;
    margin: 0;
    padding: 0;
  }

  .theme-toggle {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    border-radius: var(--radius-md);
    background: var(--color-surface-muted);
    padding: 3px;
    border: 1px solid var(--color-border);
  }

  .theme-toggle button {
    border: 1px solid transparent;
    border-radius: calc(var(--radius-md) - 2px);
    background: transparent;
    color: var(--color-muted);
    padding: 0.3rem 0.55rem;
    font: inherit;
    font-size: 0.75rem;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    white-space: nowrap;
    transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease;
    line-height: 1;
  }

  /* Mobile: shrink so the segmented control fits phone screens */
  @media (max-width: 480px) {
    .theme-toggle button {
      padding: 0.3rem 0.35rem;
      font-size: 0.7rem;
    }
  }

  .theme-toggle button:hover {
    color: var(--color-fg);
    background: color-mix(in srgb, var(--color-surface) 60%, transparent);
  }

  .theme-toggle button.active {
    border-color: var(--color-primary);
    background: var(--color-surface);
    color: var(--color-fg);
    box-shadow: 0 1px 3px color-mix(in srgb, var(--color-primary) 15%, transparent);
  }

  .theme-toggle button:focus-visible {
    outline: 2px solid var(--focus-ring);
    outline-offset: 1px;
  }

  .theme-toggle button :global(svg) {
    flex-shrink: 0;
    opacity: 0.7;
  }

  .theme-toggle button.active :global(svg) {
    opacity: 1;
  }

  .label {
    font-weight: 550;
  }

  @media (prefers-reduced-motion: reduce) {
    .theme-toggle button {
      transition: none;
    }
  }
</style>
