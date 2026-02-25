<script lang="ts">
  import { page } from '$app/state';
  import CategoryBadge from '$lib/components/CategoryBadge.svelte';
  import ConfidenceIndicator from '$lib/components/ConfidenceIndicator.svelte';
  import StatsCard from '$lib/components/StatsCard.svelte';
  import ThemeToggle from '$lib/components/ThemeToggle.svelte';
  import Toast from '$lib/components/Toast.svelte';
  import { show } from '$lib/utils/toast';
  const dark = $derived(page.url.searchParams.get('theme') === 'dark');

  function triggerToast() {
    show('Fixture toast message', 'success');
  }
</script>

<main class:dark class="fixtures">
  <h1>Simple Component Fixtures</h1>

  <section aria-label="Category badge fixture">
    <h2>CategoryBadge</h2>
    <CategoryBadge category="MALWARE" />
  </section>

  <section aria-label="Stats card fixture">
    <h2>StatsCard</h2>
    <div class="stats-fixture-grid">
      <StatsCard title="Total Domains" value={152} subtitle="tracked domains" />
      <StatsCard title="Trend Sample" value={42} subtitle="trend indicator" trendDirection="up" trendPercent={12} />
    </div>
  </section>

  <section aria-label="Theme toggle fixture">
    <h2>ThemeToggle</h2>
    <ThemeToggle />
  </section>

  <section aria-label="Confidence indicator fixture">
    <h2>ConfidenceIndicator</h2>
    <ConfidenceIndicator value={84} />
  </section>

  <section aria-label="Toast fixture">
    <h2>Toast</h2>
    <button type="button" class="show-toast" onclick={triggerToast}>Show Toast</button>
    <Toast />
  </section>
</main>

  <style>
  .fixtures {
    padding: 1rem;
    display: grid;
    gap: 1rem;
  }

  h2 {
    margin-bottom: 0.5rem;
    font-size: 1rem;
  }

  .stats-fixture-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 1rem;
    margin-top: 0.5rem;
  }

  .show-toast {
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    background: var(--color-surface);
    color: var(--color-fg);
    padding: 0.5rem 0.75rem;
    cursor: pointer;
  }
</style>
