import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/svelte';
import { afterEach, vi } from 'vitest';

vi.mock('$app/environment', () => ({
  browser: true,
  dev: false,
  building: false,
  prerendering: false
}));

afterEach(() => {
  cleanup();
  document.documentElement.classList.remove('dark');
});
