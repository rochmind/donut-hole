import type { DomainSortField } from '$lib/state/filters';
export type { DomainSortField } from '$lib/state/filters';

export type DomainListDomain = {
  id: string;
  name: string;
  root_domain: string;
  created_at?: string;
  first_seen?: string;
  last_seen?: string;
  query_count: number;
  classification?: {
    category: string;
    confidence: number;
  };
  decision?: {
    action: string;
  };
};

export function sortDomains(
  domains: DomainListDomain[],
  sort: DomainSortField,
  order: 'asc' | 'desc'
): DomainListDomain[] {
  const direction = order === 'asc' ? 1 : -1;
  const sorted = [...domains].sort((a, b) => {
    let left: string | number = '';
    let right: string | number = '';

    if (sort === 'query_count') {
      left = a.query_count;
      right = b.query_count;
    } else if (sort === 'confidence') {
      left = a.classification?.confidence ?? -1;
      right = b.classification?.confidence ?? -1;
    } else if (sort === 'created_at') {
      left = a.created_at ? new Date(a.created_at).getTime() : 0;
      right = b.created_at ? new Date(b.created_at).getTime() : 0;
    } else if (sort === 'first_seen') {
      left = a.first_seen ? new Date(a.first_seen).getTime() : (a.created_at ? new Date(a.created_at).getTime() : 0);
      right = b.first_seen ? new Date(b.first_seen).getTime() : (b.created_at ? new Date(b.created_at).getTime() : 0);
    } else if (sort === 'last_seen') {
      left = a.last_seen ? new Date(a.last_seen).getTime() : 0;
      right = b.last_seen ? new Date(b.last_seen).getTime() : 0;
    } else if (sort === 'category') {
      left = a.classification?.category?.toLowerCase() ?? '';
      right = b.classification?.category?.toLowerCase() ?? '';
    } else {
      left = a.name.toLowerCase();
      right = b.name.toLowerCase();
    }

    if (left < right) return -1 * direction;
    if (left > right) return 1 * direction;
    return 0;
  });

  return sorted;
}

export function groupDomainsByCategory(domains: DomainListDomain[]): Array<{ group: string; domains: DomainListDomain[] }> {
  const map = new Map<string, DomainListDomain[]>();

  for (const domain of domains) {
    const key = domain.classification?.category || 'Unclassified';
    const existing = map.get(key) || [];
    existing.push(domain);
    map.set(key, existing);
  }

  return Array.from(map.entries()).map(([group, groupedDomains]) => ({
    group,
    domains: groupedDomains,
  }));
}
