export type DomainSortField =
  | 'name'
  | 'query_count'
  | 'created_at'
  | 'first_seen'
  | 'confidence'
  | 'last_seen'
  | 'category';

export type FilterSortOrder = 'asc' | 'desc';
export type FilterGroup = 'none' | 'category';
export type FilterStatus = 'ALL' | 'PENDING' | 'BLOCKED' | 'ALLOWED';

export const CATEGORY_FILTER_OPTIONS = [
  { label: 'Ads', value: 'Ads' },
  { label: 'Trackers', value: 'Trackers' },
  { label: 'Porn', value: 'Porn' },
  { label: 'Malicious', value: 'Malicious' },
  { label: 'Phishing', value: 'Phishing' },
  { label: 'Ambiguous', value: 'Ambiguous' },
  { label: 'Legitimate', value: 'Legitimate' },
  { label: 'Local', value: 'Local' },
  { label: 'DNS-SD', value: 'DNS-SD' }
] as const;

export type CategoryFilterValue = (typeof CATEGORY_FILTER_OPTIONS)[number]['value'];

const CATEGORY_FILTER_VALUES: CategoryFilterValue[] = CATEGORY_FILTER_OPTIONS.map(option => option.value);
const isCategoryFilterValue = (value: string): value is CategoryFilterValue =>
  CATEGORY_FILTER_VALUES.includes(value as CategoryFilterValue);

export const STATUS_OPTIONS: FilterStatus[] = ['ALL', 'PENDING', 'BLOCKED', 'ALLOWED'];
const SORT_FIELDS: DomainSortField[] = ['name', 'query_count', 'created_at', 'first_seen', 'confidence', 'last_seen', 'category'];
const ORDER_OPTIONS: FilterSortOrder[] = ['asc', 'desc'];
const GROUP_OPTIONS: FilterGroup[] = ['none', 'category'];

export interface FilterState {
  sort: DomainSortField;
  order: FilterSortOrder;
  category: CategoryFilterValue[];
  status: FilterStatus;
  search: string;
  device: string;
  group: FilterGroup;
}

export interface FilterStateWithPage extends FilterState {
  page: number;
}

export const DEFAULT_FILTER_STATE: FilterState = {
  sort: 'created_at',
  order: 'desc',
  category: [],
  status: 'ALL',
  search: '',
  device: '',
  group: 'none'
};

export function parseFilterState(
  searchParams: URLSearchParams,
  overrides: Partial<FilterState> = {}
): FilterStateWithPage {
  const defaults: FilterState = { ...DEFAULT_FILTER_STATE, ...overrides };
  const paramsPage = Number(searchParams.get('page'));
  const page = Number.isNaN(paramsPage) || paramsPage < 1 ? 1 : paramsPage;

  const rawSort = searchParams.get('sort');
  const sort = rawSort && SORT_FIELDS.includes(rawSort as DomainSortField) ? (rawSort as DomainSortField) : defaults.sort;

  const rawOrder = searchParams.get('order');
  const order = rawOrder && ORDER_OPTIONS.includes(rawOrder as FilterSortOrder) ? (rawOrder as FilterSortOrder) : defaults.order;

  const rawStatus = searchParams.get('status');
  const statusCandidate = rawStatus?.toUpperCase();
  const status = statusCandidate && STATUS_OPTIONS.includes(statusCandidate as FilterStatus)
    ? (statusCandidate as FilterStatus)
    : defaults.status;

  const rawCategory = searchParams.get('category');
  const parsedCategories: CategoryFilterValue[] = rawCategory
    ? rawCategory
        .split(',')
        .map(value => value.trim())
        .filter((value): value is CategoryFilterValue => value.length > 0 && isCategoryFilterValue(value))
    : [];
  const category = parsedCategories.length ? parsedCategories : defaults.category;

  const rawSearch = searchParams.get('search');
  const search = rawSearch ?? defaults.search;

  const rawDevice = searchParams.get('device');
  const device = rawDevice?.trim() ?? defaults.device;

  const rawGroup = searchParams.get('group');
  const group = rawGroup && GROUP_OPTIONS.includes(rawGroup as FilterGroup) ? (rawGroup as FilterGroup) : defaults.group;

  return { page, sort, order, status, category, search, device, group };
}

export function syncFiltersToUrl(params: URLSearchParams, filters: FilterState, nextPage: number): URLSearchParams {
  params.set('page', String(nextPage));
  params.set('sort', filters.sort);
  params.set('order', filters.order);

  const filteredCategories = filters.category.filter(Boolean);
  if (filteredCategories.length) {
    params.set('category', filteredCategories.join(','));
  } else {
    params.delete('category');
  }

  if (filters.status && filters.status !== 'ALL') {
    params.set('status', filters.status.toLowerCase());
  } else {
    params.delete('status');
  }

  const trimmedSearch = filters.search.trim();
  if (trimmedSearch) {
    params.set('search', trimmedSearch);
  } else {
    params.delete('search');
  }

  const trimmedDevice = filters.device.trim();
  if (trimmedDevice) {
    params.set('device', trimmedDevice);
  } else {
    params.delete('device');
  }

  if (filters.group && filters.group !== 'none') {
    params.set('group', filters.group);
  } else {
    params.delete('group');
  }

  return params;
}

export interface ApiFilterParams {
  sort: DomainSortField;
  order: FilterSortOrder;
  category?: string;
  status?: string;
  search?: string;
  device?: string;
}

export function buildApiFilters(filters: FilterState): ApiFilterParams {
  const payload: ApiFilterParams = {
    sort: filters.sort,
    order: filters.order
  };

  const filteredCategories = filters.category.filter(Boolean);
  if (filteredCategories.length) {
    payload.category = filteredCategories.join(',');
  }

  const normalizedStatus = filters.status.toLowerCase();
  if (normalizedStatus !== 'all') {
    payload.status = normalizedStatus;
  }

  const trimmedSearch = filters.search.trim();
  if (trimmedSearch) {
    payload.search = trimmedSearch;
  }

  const trimmedDevice = filters.device.trim();
  if (trimmedDevice) {
    payload.device = trimmedDevice;
  }

  return payload;
}
