<script lang="ts">
  import { onMount } from 'svelte';
  import { createToaster } from '@ark-ui/svelte/toast';
  import { page } from '$app/state';
  import { UiBadge, UiCard, UiDialog, UiProgress, UiSwitch, UiTable, UiToast } from '$wrappers';
  import { badgeFixture, progressFixture, tableHeaders, tableRows } from '$lib/test/fixtures/component-fixtures';

  let checked = $state(true);
  let dark = $derived(page.url.searchParams.get('theme') === 'dark');
  const toaster = createToaster({ placement: 'bottom-end', overlap: false, max: 1 });

  onMount(() => {
    toaster.create({
      title: 'Fixture toast',
      description: 'Snapshot capture',
      duration: 10000,
      type: 'info'
    });
  });
</script>

<main class:dark class="fixture-page">
  <h1>Ark Wrapper Fixtures</h1>

  <section aria-label="badge">
    <UiBadge tone={badgeFixture.tone}>{badgeFixture.label}</UiBadge>
  </section>

  <section aria-label="card">
    <UiCard title="Wrapper Card">Card content</UiCard>
  </section>

  <section aria-label="progress">
    <UiProgress value={progressFixture.value} label={progressFixture.label} />
  </section>

  <section aria-label="switch">
    <UiSwitch bind:checked label="Notifications" />
  </section>

  <section aria-label="table">
    <UiTable headers={tableHeaders} rows={tableRows} />
  </section>

  <section aria-label="dialog">
    <UiDialog open={true} title="Fixture dialog" description="Dialog wrapper check" triggerLabel="Open">
      Dialog body text
    </UiDialog>
  </section>

  <UiToast {toaster} />
</main>

<style>
  .fixture-page {
    display: grid;
    gap: 1rem;
    padding: 1rem;
  }
</style>
