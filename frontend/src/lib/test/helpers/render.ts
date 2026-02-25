import { render } from '@testing-library/svelte';

export function renderWithTheme(component: any, options?: { props?: Record<string, unknown>; dark?: boolean }) {
  document.documentElement.classList.toggle('dark', Boolean(options?.dark));
  return render(component, { props: options?.props ?? {} });
}
