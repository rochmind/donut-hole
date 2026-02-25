<script lang="ts">
  import { UiBadge } from '$wrappers';

  const { category = '' } = $props<{ category?: string }>();

  const dangerCategories = new Set(['MALWARE', 'PHISHING', 'SPAM']);
  const warningCategories = new Set(['CRYPTO', 'ADULT', 'GAMBLING', 'TRACKING', 'AD_TRACKING', 'ADVERTISING']);
  const successCategories = new Set(['BENIGN', 'EDUCATION', 'BUSINESS', 'TECHNOLOGY']);

  const tone = $derived(
    dangerCategories.has(category)
      ? 'danger'
      : warningCategories.has(category)
        ? 'warning'
        : successCategories.has(category)
          ? 'success'
          : 'info'
  );

  const label = $derived(category.replaceAll('_', ' '));
</script>

<span aria-label={`Category ${label}`}>
  <UiBadge {tone}>{label}</UiBadge>
</span>
