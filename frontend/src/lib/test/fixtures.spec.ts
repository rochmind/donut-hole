import { describe, expect, it } from 'vitest';
import { badgeFixture, progressFixture, tableHeaders, tableRows } from './fixtures/component-fixtures';

describe('component fixtures', () => {
  it('match expected shape', () => {
    expect(tableHeaders.length).toBeGreaterThan(0);
    expect(tableRows.length).toBeGreaterThan(0);
    expect(progressFixture.value).toBeGreaterThanOrEqual(0);
    expect(badgeFixture.tone).toBe('success');
  });
});
