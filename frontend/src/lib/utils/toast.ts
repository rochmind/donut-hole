import { createToaster } from '@ark-ui/svelte/toast';

// Outcome toast types - info is handled by snackbar separately
type ToastType = 'success' | 'error';

const titleByType: Record<ToastType, string> = {
  success: 'Success',
  error: 'Error'
};

// Toast channel for operation outcomes (top-right)
export const toaster = createToaster({
  placement: 'top-end',
  overlap: false,
  gap: 8,
  max: 3
});

// Snackbar channel for informational/transient messages (bottom-center)
export const snackbarToaster = createToaster({
  placement: 'bottom',
  overlap: false,
  gap: 8,
  max: 1
});

/**
 * Show an outcome toast notification.
 * - success: auto-dismisses after 4000ms
 * - error: persists until dismissed by user
 */
export function show(message: string, type: ToastType = 'success') {
  const duration = type === 'error' ? Infinity : 4000;
  
  toaster.create({
    title: titleByType[type],
    description: message,
    type,
    duration
  });
}

/**
 * Show a transient snackbar for informational/start feedback.
 * Auto-dismisses after 2500ms. Max 1 visible at a time (new replaces old).
 */
export function snackbar(message: string) {
  snackbarToaster.create({
    description: message,
    type: 'info',
    duration: 2500
  });
}
