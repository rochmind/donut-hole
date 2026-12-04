/** API client for backend communication */
const API_BASE = '/api/v1';

class ApiClient {
  private token: string | null = null;

  setToken(token: string | null) {
    this.token = token;
    if (token) {
      localStorage.setItem('auth_token', token);
    } else {
      localStorage.removeItem('auth_token');
    }
  }

  getToken(): string | null {
    if (!this.token) {
      this.token = localStorage.getItem('auth_token');
    }
    return this.token;
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const token = this.getToken();
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
      ...options.headers,
    };

    if (token) {
      (headers as Record<string, string>)['Authorization'] = `Bearer ${token}`;
    }

    const response = await fetch(`${API_BASE}${endpoint}`, {
      ...options,
      headers,
    });

    // Handle 204 No Content (used for toggle-off operations)
    if (response.status === 204) {
      return null as any;
    }

    if (!response.ok) {
      if (response.status === 401) {
        this.setToken(null);
        window.location.href = '/login';
      }
      throw new Error(`API Error: ${response.statusText}`);
    }

    return response.json();
  }

  // Auth
  async login(username: string, password: string) {
    const result = await this.request<{ access_token: string; token_type: string }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    });
    this.setToken(result.access_token);
    return result;
  }

  async logout() {
    await this.request('/auth/logout', { method: 'POST' });
    this.setToken(null);
  }

  // Config
  async getConfig() {
    return this.request<any>('/config/settings', { cache: 'no-store' });
  }

  async updatePiholeConfig(payload: {
    pihole_url: string;
    pihole_password: string | null;
    pihole_url_2: string;
    pihole_password_2: string | null;
  }) {
    return this.request<any>('/config/pihole', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  }

  async updateOllamaConfig(payload: {
    ollama_base_url: string;
    ollama_model: string;
    embedding_model: string;
  }) {
    return this.request<any>('/config/ollama', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  }

  // Domains
  async getDomains(params: {
    page?: number;
    limit?: number;
    sort?: string;
    order?: string;
    category?: string;
    status?: string;
    search?: string;
    device?: string;
    group?: string;
  } = {}) {
    const searchParams = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined) {
        searchParams.append(key, String(value));
      }
    });
    return this.request<any>(`/domains?${searchParams}`);
  }

  async getDevices() {
    return this.request<string[]>('/domains/devices');
  }

  async ingestDomains() {
    return this.request<any>('/domains/ingest', { method: 'POST' });
  }

  async analyzeAllDomains() {
    return this.request<any>('/domains/analyze', { method: 'POST' });
  }

  async getDomain(id: string) {
    return this.request<any>(`/domains/${id}`);
  }

  async classifyDomain(id: string) {
    return this.request<any>(`/domains/${id}/classify`, { method: 'POST' });
  }

  async updateClassification(id: string, category: string) {
    return this.request<any>(`/domains/${id}/classification`, {
      method: 'PATCH',
      body: JSON.stringify({ category }),
    });
  }

  async setDecision(domainId: string, action: string): Promise<any | null> {
    return this.request<any>(`/domains/${domainId}/decision`, {
      method: 'POST',
      body: JSON.stringify({ action }),
    });
  }

  async bulkDecision(domainIds: string[], action: string) {
    return this.request<any>('/domains/bulk-decision', {
      method: 'POST',
      body: JSON.stringify({ domain_ids: domainIds, action }),
    });
  }

  async bulkCategory(domainIds: string[], category: string) {
    return this.request<any>('/domains/bulk-category', {
      method: 'POST',
      body: JSON.stringify({ domain_ids: domainIds, category }),
    });
  }

  // Stats
  async getStats() {
    return this.request<any>('/stats');
  }

  async getTimeSeries(period: string = 'week') {
    const query = new URLSearchParams();
    if (period) {
      query.set('period', period);
    }
    const qs = query.toString();
    return this.request<any>(`/stats/timeseries${qs ? `?${qs}` : ''}`);
  }

  // Usage / Cost Tracking
  async getUsage(params?: { provider?: string; model?: string; limit?: number; offset?: number }) {
    const query = new URLSearchParams();
    if (params?.provider) query.set('provider', params.provider);
    if (params?.model) query.set('model', params.model);
    if (params?.limit) query.set('limit', params.limit.toString());
    if (params?.offset) query.set('offset', params.offset.toString());
    const qs = query.toString();
    return this.request<any>(`/usage${qs ? '?' + qs : ''}`);
  }

  async getUsageSummary() {
    return this.request<any>('/usage/summary');
  }

  async getCostHistory(params?: { start?: string; end?: string; domainId?: string }) {
    const query = new URLSearchParams();
    if (params?.start) query.set('start', params.start);
    if (params?.end) query.set('end', params.end);
    if (params?.domainId) query.set('domain_id', params.domainId);
    const qs = query.toString();
    return this.request<any>(`/costs/history${qs ? '?' + qs : ''}`);
  }

  // Export
  async createExport(format: string = 'hosts') {
    return this.request<any>('/export', {
      method: 'POST',
      body: JSON.stringify({ format }),
    });
  }

  async getScheduledExports() {
    const response = await this.request<{ items?: any[] } | any[]>('/export/scheduled');
    return Array.isArray(response) ? response : (response.items ?? []);
  }

  async createScheduledExport(data: {
    name: string;
    schedule_cron: string;
    format: string;
    is_active: boolean;
  }) {
    return this.request<any>('/export/scheduled', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  /**
   * Download an export file with authentication.
   * Returns the blob and suggested filename.
   */
  async downloadExport(exportId: string): Promise<{ blob: Blob; filename: string }> {
    const token = this.getToken();
    const headers: HeadersInit = {};

    if (token) {
      (headers as Record<string, string>)['Authorization'] = `Bearer ${token}`;
    }

    const response = await fetch(`${API_BASE}/export/download/${exportId}`, { headers });

    if (!response.ok) {
      if (response.status === 401) {
        this.setToken(null);
        window.location.href = '/login';
      }
      throw new Error(`Download failed: ${response.status} ${response.statusText}`);
    }

    const blob = await response.blob();
    let filename = 'donuthole_export.txt';

    const disposition = response.headers.get('content-disposition');
    if (disposition) {
      const match = /filename="?([^";]+)"?/i.exec(disposition);
      if (match) {
        filename = match[1];
      }
    }

    return { blob, filename };
  }
}

export const api = new ApiClient();
