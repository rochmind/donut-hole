import { describe, expect, it } from 'vitest';

import { groupDomainsByCategory, sortDomains, type DomainListDomain } from './domain-list-utils';

const sample: DomainListDomain[] = [
  {
    id: '1',
    name: 'bravo.com',
    root_domain: 'bravo.com',
    query_count: 40,
    created_at: '2026-02-19T10:00:00Z',
    classification: { category: 'Tracker', confidence: 88 },
  },
  {
    id: '2',
    name: 'alpha.com',
    root_domain: 'alpha.com',
    query_count: 10,
    created_at: '2026-02-20T10:00:00Z',
    classification: { category: 'Tracker', confidence: 55 },
  },
  {
    id: '3',
    name: 'zeta.com',
    root_domain: 'zeta.com',
    query_count: 25,
    created_at: '2026-02-18T10:00:00Z',
    classification: { category: 'Legitimate', confidence: 92 },
  },
];

describe('domain list sorting/grouping', () => {
  it('sorts by confidence while preserving descending order', () => {
    const sorted = sortDomains(sample, 'confidence', 'desc');
    expect(sorted.map((domain) => domain.id)).toEqual(['3', '1', '2']);
  });

  it('sorts by created_at ascending', () => {
    const sorted = sortDomains(sample, 'created_at', 'asc');
    expect(sorted.map((domain) => domain.id)).toEqual(['3', '1', '2']);
  });

  it('keeps active sort ordering within grouped categories', () => {
    const sorted = sortDomains(sample, 'query_count', 'asc');
    const groups = groupDomainsByCategory(sorted);
    const tracker = groups.find((group) => group.group === 'Tracker');

    expect(tracker?.domains.map((domain) => domain.id)).toEqual(['2', '1']);
  });
});
