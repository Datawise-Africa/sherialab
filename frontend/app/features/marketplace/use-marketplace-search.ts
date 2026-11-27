/**
 * Marketplace search state, held in the URL.
 *
 * Unlike the case-search page (which keeps filters in Redux), marketplace
 * filters live in the query string. A client comparing advocates will send that
 * link to someone, or refresh it, or hit back — and all three have to survive.
 * The params map 1:1 onto what the API takes, so the visible URL is also the
 * request.
 *
 * `undefined` and "absent" mean the same thing throughout: a tri-state filter
 * that is not in the URL has no opinion, which is different from being false.
 */

import { useCallback, useMemo } from 'react';
import { useSearchParams } from 'react-router';
import type {
  MarketplaceFilters,
  MarketplaceSearchType,
  MarketplaceSort,
} from '~/lib/types/marketplace';

import { useMarketplaceSearchQuery } from './queries';

const SEARCH_TYPES: MarketplaceSearchType[] = ['all', 'lawyers', 'firms'];
const SORTS: MarketplaceSort[] = [
  'relevance',
  'rating',
  'reviews',
  'experience',
  'newest',
];

/** Array-valued filters, in the order the sidebar renders them. */
export const ARRAY_FILTER_KEYS = [
  'practice_area',
  'specialization',
  'county',
  'language',
] as const;

export type ArrayFilterKey = (typeof ARRAY_FILTER_KEYS)[number];

const readTriState = (raw: string | null): boolean | undefined => {
  if (raw === null || raw === '') return undefined;
  return raw === 'true';
};

const readNumber = (raw: string | null): number | undefined => {
  if (!raw) return undefined;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : undefined;
};

/**
 * Read filters out of the URL.
 *
 * Unknown values fall back to the default rather than throwing: a stale
 * bookmark carrying a retired practice-area slug should show results, not an
 * error page.
 */
export function parseFilters(params: URLSearchParams): MarketplaceFilters {
  const type = params.get('type') as MarketplaceSearchType | null;
  const sort = params.get('sort') as MarketplaceSort | null;
  const page = readNumber(params.get('page')) ?? 1;

  return {
    q: params.get('q') ?? '',
    type: type && SEARCH_TYPES.includes(type) ? type : 'all',
    practice_area: params.getAll('practice_area'),
    specialization: params.getAll('specialization'),
    county: params.getAll('county'),
    language: params.getAll('language'),
    city: params.get('city') ?? '',
    remote: readTriState(params.get('remote')),
    verified: readTriState(params.get('verified')),
    min_rating: readNumber(params.get('min_rating')),
    sort: sort && SORTS.includes(sort) ? sort : 'relevance',
    page: page > 0 ? page : 1,
  };
}

/** Serialize filters back into a query string, omitting everything at default. */
function toSearchParams(filters: MarketplaceFilters): URLSearchParams {
  const params = new URLSearchParams();

  if (filters.q) params.set('q', filters.q);
  if (filters.type !== 'all') params.set('type', filters.type);
  if (filters.city) params.set('city', filters.city);
  if (filters.sort !== 'relevance') params.set('sort', filters.sort);
  if (filters.page > 1) params.set('page', String(filters.page));
  if (filters.remote !== undefined)
    params.set('remote', String(filters.remote));
  if (filters.verified !== undefined) {
    params.set('verified', String(filters.verified));
  }
  if (filters.min_rating !== undefined) {
    params.set('min_rating', String(filters.min_rating));
  }

  for (const key of ARRAY_FILTER_KEYS) {
    for (const slug of filters[key]) params.append(key, slug);
  }

  return params;
}

/** How many filters are active, for the "Filters (3)" badge and Clear button. */
export function countActiveFilters(filters: MarketplaceFilters): number {
  let count = 0;
  for (const key of ARRAY_FILTER_KEYS) count += filters[key].length;
  if (filters.city) count += 1;
  if (filters.remote !== undefined) count += 1;
  if (filters.verified !== undefined) count += 1;
  if (filters.min_rating !== undefined) count += 1;
  return count;
}

interface UseMarketplaceSearchOptions {
  /** Locks the result type — used by `/lawyers` and `/firms` directories. */
  forcedType?: MarketplaceSearchType;
}

export function useMarketplaceSearch({
  forcedType,
}: UseMarketplaceSearchOptions = {}) {
  const [searchParams, setSearchParams] = useSearchParams();

  const filters = useMemo(() => {
    const parsed = parseFilters(searchParams);
    return forcedType ? { ...parsed, type: forcedType } : parsed;
  }, [searchParams, forcedType]);

  /**
   * Apply a patch and write it back to the URL.
   *
   * Any change other than paging resets to page 1 — landing on page 4 of a
   * freshly narrowed result set is the classic way to show someone an empty
   * page and let them think there are no results.
   */
  const update = useCallback(
    (patch: Partial<MarketplaceFilters>) => {
      const current = parseFilters(searchParams);
      const next: MarketplaceFilters = {
        ...current,
        ...patch,
        page: patch.page ?? 1,
      };
      // `replace` on filter changes keeps the back button meaningful: it should
      // leave the search, not walk back through every checkbox that was ticked.
      setSearchParams(toSearchParams(next), {
        replace: patch.page === undefined,
        preventScrollReset: true,
      });
    },
    [searchParams, setSearchParams]
  );

  const toggleArrayFilter = useCallback(
    (key: ArrayFilterKey, slug: string) => {
      const current = parseFilters(searchParams)[key];
      const next = current.includes(slug)
        ? current.filter((value) => value !== slug)
        : [...current, slug];
      update({ [key]: next } as Partial<MarketplaceFilters>);
    },
    [searchParams, update]
  );

  const clearAll = useCallback(() => {
    // The query and the result type survive a filter clear — someone clearing
    // filters is narrowing differently, not starting over.
    const current = parseFilters(searchParams);
    setSearchParams(
      toSearchParams({
        ...current,
        practice_area: [],
        specialization: [],
        county: [],
        language: [],
        city: '',
        remote: undefined,
        verified: undefined,
        min_rating: undefined,
        page: 1,
      }),
      { replace: true, preventScrollReset: true }
    );
  }, [searchParams, setSearchParams]);

  const searchQuery = useMarketplaceSearchQuery(filters);

  return {
    filters,
    update,
    toggleArrayFilter,
    clearAll,
    activeFilterCount: countActiveFilters(filters),
    searchQuery,
  };
}
