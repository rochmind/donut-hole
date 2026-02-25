import { writable } from 'svelte/store';
import { api } from '$lib/api/client';

interface AuthState {
  isAuthenticated: boolean;
  loading: boolean;
}

function createAuthStore() {
  const { subscribe, set, update } = writable<AuthState>({
    isAuthenticated: false,
    loading: true,
  });

  return {
    subscribe,
    
    init: () => {
      const token = api.getToken();
      set({
        isAuthenticated: !!token,
        loading: false,
      });
    },

    login: async (username: string, password: string) => {
      update(s => ({ ...s, loading: true }));
      try {
        await api.login(username, password);
        set({ isAuthenticated: true, loading: false });
        return true;
      } catch (error) {
        update(s => ({ ...s, loading: false }));
        throw error;
      }
    },

    logout: async () => {
      try {
        await api.logout();
      } finally {
        set({ isAuthenticated: false, loading: false });
      }
    },
  };
}

export const auth = createAuthStore();
