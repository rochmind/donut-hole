import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { tick } from 'svelte';
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';

const defaultDomainsResponse = {
  items: [],
  pagination: { page: 1, limit: 50, total: 0, total_pages: 1 }
};

beforeAll(() => {
  if (!window.matchMedia) {
    window.matchMedia = () => ({
      matches: false,
      media: '',
      onchange: null,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      addListener: () => undefined,
      removeListener: () => undefined,
      dispatchEvent: () => false
    });
  }
});

vi.mock('$app/navigation', () => ({
  goto: vi.fn(() => Promise.resolve())
}));

vi.mock('$app/state', () => {
  const url = new URL('http://localhost/domains');
  const page = {
    url,
    subscribe(run: (value: { url: URL }) => void) {
      run({ url });
      return () => undefined;
    }
  };
  return { page };
});

vi.mock('$lib/api/client', () => ({
  api: {
    getDomains: vi.fn(() => Promise.resolve(defaultDomainsResponse)),
    ingestDomains: vi.fn(() => Promise.resolve({ message: '', count: 0 })),
    analyzeAllDomains: vi.fn(() => Promise.resolve({ message: '' })),
    classifyDomain: vi.fn(() => Promise.resolve()),
    setDecision: vi.fn(() => Promise.resolve()),
    bulkDecision: vi.fn(() => Promise.resolve())
  }
}));

import { goto } from '$app/navigation';
import { api } from '$lib/api/client';
import DomainsPage from './+page.svelte';

const mockGoto = vi.mocked(goto);
const mockGetDomains = vi.mocked(api.getDomains);

describe('domains search input', () => {
  let searchInput: HTMLInputElement;
  let searchButton: HTMLButtonElement;

  beforeEach(async () => {
    mockGoto.mockClear();
    mockGetDomains.mockClear();

    render(DomainsPage);
    await waitFor(() => expect(mockGetDomains).toHaveBeenCalled());
    mockGetDomains.mockClear();
    await tick();
    searchInput = screen.getByLabelText('Search domains') as HTMLInputElement;
    searchButton = screen.getByLabelText('Submit search') as HTMLButtonElement;
  });

  afterEach(() => {
    cleanup();
  });

  it('updates the search value immediately as the user types', async () => {
    await fireEvent.input(searchInput, { target: { value: 'immediate' } });
    await tick();
    expect(searchInput.value).toBe('immediate');
  });

  it('does NOT trigger API call while typing (no auto-search)', async () => {
    await fireEvent.input(searchInput, { target: { value: 'typing' } });
    await tick();
    // Wait a bit to ensure no debounced call happens
    await new Promise(resolve => setTimeout(resolve, 400));
    expect(mockGetDomains).toHaveBeenCalledTimes(0);
  });

  it('triggers search when clicking the search button', async () => {
    await fireEvent.input(searchInput, { target: { value: 'button-search' } });
    await tick();
    await fireEvent.click(searchButton);
    await tick();
    await waitFor(() => expect(mockGetDomains).toHaveBeenCalledTimes(1));
    expect(mockGetDomains.mock.calls[0][0].search).toBe('button-search');
  });

  it('triggers search when pressing Enter key', async () => {
    await fireEvent.input(searchInput, { target: { value: 'enter-search' } });
    await tick();
    await fireEvent.keyDown(searchInput, { key: 'Enter' });
    await tick();
    await waitFor(() => expect(mockGetDomains).toHaveBeenCalledTimes(1));
    expect(mockGetDomains.mock.calls[0][0].search).toBe('enter-search');
  });

  it('includes the trimmed search parameter when calling the API', async () => {
    await fireEvent.input(searchInput, { target: { value: '  trimmed  ' } });
    await tick();
    await fireEvent.click(searchButton);
    await tick();
    await waitFor(() => expect(mockGetDomains).toHaveBeenCalledTimes(1));
    expect(mockGetDomains.mock.calls[0][0].search).toBe('trimmed');
  });

  it('omits the search parameter when the input is empty', async () => {
    await fireEvent.click(searchButton);
    await tick();
    await waitFor(() => expect(mockGetDomains).toHaveBeenCalledTimes(1));
    expect(mockGetDomains.mock.calls[0][0].search).toBeUndefined();
  });
});
