<script lang="ts">
  import { UiToast } from '$wrappers';
  import { toaster } from '$lib/utils/toast';
</script>

<div aria-label="Notifications" role="status">
  <UiToast {toaster} />
</div>
