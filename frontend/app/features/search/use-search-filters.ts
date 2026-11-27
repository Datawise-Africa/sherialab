/**
 * Composition hook — bridges useTableFilters('search') with search React Query hooks.
 *
 * Provides search-specific filter actions (toggleArrayFilter, setYearRange,
 * toggleYear) on top of the generic table filter state, and wires up
 * useSearchCasesQuery with the derived SearchParams.
 *
 * Filter dimensions exposed (matching the backend exactly — see
 * datawise_gpt views.py CaseSearchView):
 *   - courts          (court_level)
 *   - judges          (judge name substring match)
 *   - categories      (case category, e.g. Judgment / Ruling)
 *   - legal_domains   (area of law, e.g. Civil / Criminal)
 *   - outcomes        (Allowed / Dismissed / Acquitted / ...)
 *   - years           (multi-select discrete years)
 *   - year_from + year_to (range fallback for the slider)
 */

import { useMemo } from 'react';
import { useTableFilters } from '~/store/filters/use-table-filters';
import { useSearchCasesQuery, useSearchFiltersQuery } from './queries';
import type { SearchParams, SearchSort } from '~/lib/types/search';
import type { FilterValue } from '~/store/slices/table-filters-slice';

const CURRENT_YEAR = new Date().getFullYear();
const DEFAULT_MIN_YEAR = 1990;
const TABLE_KEY = 'search';

export type ArrayFilterKey =
  | 'courts'
  | 'judges'
  | 'categories'
  | 'legal_domains'
  | 'outcomes';

/** All array-valued filter dimensions, in display order. */
export const ARRAY_FILTER_KEYS: ArrayFilterKey[] = [
  'courts',
  'categories',
  'legal_domains',
  'outcomes',
  'judges',
];

const asArray = (v: FilterValue | undefined): string[] | undefined => {
  if (!v) return undefined;
  return Array.isArray(v) ? v : [v];
};

const asNumberArray = (v: FilterValue | undefined): number[] | undefined => {
  const arr = asArray(v);
  if (!arr) return undefined;
  const nums = arr.map(Number).filter(Number.isFinite);
  return nums.length > 0 ? nums : undefined;
};

/** Convert table filter state into typed SearchParams for the API. */
function toSearchParams(
  state: ReturnType<typeof useTableFilters>['state']
): SearchParams {
  return {
    q: state.search || undefined,
    courts: asArray(state.filters.courts),
    judges: asArray(state.filters.judges),
    categories: asArray(state.filters.categories),
    legal_domains: asArray(state.filters.legal_domains),
    outcomes: asArray(state.filters.outcomes),
    years: asNumberArray(state.filters.years),
    year_from: state.filters.year_from
      ? Number(state.filters.year_from)
      : undefined,
    year_to: state.filters.year_to ? Number(state.filters.year_to) : undefined,
    sort: (state.filters.sort as SearchSort) || undefined,
    page: state.page,
    page_size: state.limit,
  };
}

export function useSearchFilters() {
  const tableFilters = useTableFilters(TABLE_KEY);
  const {
    state,
    setSearch,
    setFilter,
    removeFilter,
    setPage,
    setLimit,
    reset,
  } = tableFilters;

  const searchParams = useMemo(() => toSearchParams(state), [state]);

  // Has the user expressed any search intent?
  const hasCriteria = useMemo(() => {
    if ((state.search?.trim().length ?? 0) > 0) return true;
    if (state.filters.year_from || state.filters.year_to) return true;
    for (const key of ARRAY_FILTER_KEYS) {
      const v = state.filters[key];
      if (Array.isArray(v) && v.length > 0) return true;
    }
    const years = state.filters.years;
    if (Array.isArray(years) && years.length > 0) return true;
    return false;
  }, [state.search, state.filters]);

  // React Query — only fetch when user has criteria
  const searchQuery = useSearchCasesQuery(searchParams, hasCriteria);
  const filtersQuery = useSearchFiltersQuery();

  const actions = useMemo(
    () => ({
      setSearchQuery: (query: string) => setSearch(query),
      setPage,
      setLimit,

      /** Toggle a value in any array filter (courts / categories / legal_domains / outcomes / judges). */
      toggleArrayFilter: (
        key: ArrayFilterKey,
        value: string,
        checked: boolean
      ) => {
        const current = (state.filters[key] as string[] | undefined) ?? [];
        const next = checked
          ? Array.from(new Set([...current, value]))
          : current.filter((item) => item !== value);
        if (next.length > 0) {
          setFilter(key, next);
        } else {
          removeFilter(key);
        }
      },

      /** Replace an array filter wholesale — what a multi-select hands back. */
      setArrayFilter: (key: ArrayFilterKey, values: ReadonlyArray<string>) => {
        if (values.length > 0) setFilter(key, [...values]);
        else removeFilter(key);
      },

      /** Remove a single value from any array filter (chip removal). */
      removeArrayFilterValue: (key: ArrayFilterKey, value: string) => {
        const current = (state.filters[key] as string[] | undefined) ?? [];
        const next = current.filter((item) => item !== value);
        if (next.length > 0) {
          setFilter(key, next);
        } else {
          removeFilter(key);
        }
      },

      /** Toggle a discrete year (multi-select chips). */
      toggleYear: (year: number, checked: boolean) => {
        const current = ((state.filters.years as string[] | undefined) ?? [])
          .map(Number)
          .filter(Number.isFinite);
        const next = checked
          ? Array.from(new Set([...current, year]))
          : current.filter((y) => y !== year);
        if (next.length > 0) {
          // Discrete year selection clears any range so the API uses `years`.
          removeFilter('year_from');
          removeFilter('year_to');
          setFilter('years', next.map(String));
        } else {
          removeFilter('years');
        }
      },

      /** Set the inclusive year range for the slider. Clears discrete year list. */
      setYearRange: (range: [number, number]) => {
        removeFilter('years');
        setFilter('year_from', String(range[0]));
        setFilter('year_to', String(range[1]));
      },

      /** Clear every year-related filter. */
      clearYears: () => {
        removeFilter('years');
        removeFilter('year_from');
        removeFilter('year_to');
      },

      setSort: (sort: SearchSort) => {
        setFilter('sort', sort);
      },

      /** Full reset — clears all filters and search. */
      clearAll: () => reset(),
    }),
    [
      state.filters,
      setSearch,
      setFilter,
      removeFilter,
      setPage,
      setLimit,
      reset,
    ]
  );

  // Year state derived from filters
  const yearRange: [number, number] = useMemo(
    () => [
      state.filters.year_from
        ? Number(state.filters.year_from)
        : DEFAULT_MIN_YEAR,
      state.filters.year_to ? Number(state.filters.year_to) : CURRENT_YEAR,
    ],
    [state.filters.year_from, state.filters.year_to]
  );

  const selectedYears: number[] = useMemo(() => {
    const v = state.filters.years;
    if (!Array.isArray(v)) return [];
    return v.map(Number).filter(Number.isFinite);
  }, [state.filters.years]);

  // Typed selections for UI
  const selectedCourts = (state.filters.courts as string[] | undefined) ?? [];
  const selectedJudges = (state.filters.judges as string[] | undefined) ?? [];
  const selectedCategories =
    (state.filters.categories as string[] | undefined) ?? [];
  const selectedLegalDomains =
    (state.filters.legal_domains as string[] | undefined) ?? [];
  const selectedOutcomes =
    (state.filters.outcomes as string[] | undefined) ?? [];

  return {
    // State
    state,
    searchParams,
    hasCriteria,
    yearRange,
    selectedYears,
    selectedCourts,
    selectedJudges,
    selectedCategories,
    selectedLegalDomains,
    selectedOutcomes,

    // Queries
    searchQuery,
    filtersQuery,

    // Actions
    ...actions,
  };
}
