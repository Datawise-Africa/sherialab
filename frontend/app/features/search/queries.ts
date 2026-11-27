/**
 * Search data-access — search service + React Query read hooks.
 */

import { useQuery } from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';
import type {
  FacetValue,
  SearchCase,
  SearchFiltersResponse,
  SearchParams,
  SearchResponse,
  YearFacet,
} from '~/lib/types/search';

import { searchKeys } from './query-keys';

const joinValues = (values?: string[]) =>
  values && values.length > 0 ? values.join(',') : undefined;

const joinNumbers = (values?: number[]) =>
  values && values.length > 0 ? values.map(String).join(',') : undefined;

/** Dedupe `[{value, count}]` facet lists case-insensitively, keeping highest count. */
const dedupeFacetValues = <T extends FacetValue | YearFacet>(
  values: T[] | undefined
): T[] => {
  if (!values) return [];
  const seen = new Map<string, T>();
  for (const item of values) {
    const key = String(item.value).trim().toLowerCase();
    if (!key) continue;
    const existing = seen.get(key);
    if (!existing || item.count > existing.count) {
      seen.set(key, item);
    }
  }
  return Array.from(seen.values());
};

const normalizeFiltersResponse = (
  filters: SearchFiltersResponse
): SearchFiltersResponse => ({
  judges: dedupeFacetValues(filters.judges),
  courts: dedupeFacetValues(filters.courts),
  categories: dedupeFacetValues(filters.categories),
  legal_domains: dedupeFacetValues(filters.legal_domains),
  outcomes: dedupeFacetValues(filters.outcomes),
  years: dedupeFacetValues(filters.years),
});

const buildSearchParams = (params: SearchParams) => ({
  q: params.q || undefined,
  judges: joinValues(params.judges),
  courts: joinValues(params.courts),
  categories: joinValues(params.categories),
  legal_domains: joinValues(params.legal_domains),
  outcomes: joinValues(params.outcomes),
  years: joinNumbers(params.years),
  year_from: params.year_from,
  year_to: params.year_to,
  page: params.page,
  page_size: params.page_size,
  sort: params.sort,
});

export const searchService = {
  /**
   * @param metered when true, marks the request as a genuine user-initiated
   *   search (via the X-Search-Intent header) so the backend counts it toward
   *   the anonymous free-usage limit. Dashboard/stat calls leave this false so
   *   they never count. The backend also ignores pagination and browse-all
   *   loads, so it is safe to set this on every search-page query.
   */
  async searchCases(
    params: SearchParams,
    { metered = false }: { metered?: boolean } = {}
  ): Promise<SearchResponse> {
    const response = await apiClient.get<SearchResponse>(
      '/chatbot/search/cases/',
      {
        params: buildSearchParams(params),
        headers: metered ? { 'X-Search-Intent': 'user' } : undefined,
      }
    );
    return response.data;
  },

  async getFilters(): Promise<SearchFiltersResponse> {
    const response = await apiClient.get<SearchFiltersResponse>(
      '/chatbot/search/filters/'
    );
    return normalizeFiltersResponse(response.data);
  },

  async getCase(caseId: string | number): Promise<SearchCase> {
    const response = await apiClient.get<SearchCase>(
      `/chatbot/cases/${caseId}/`
    );
    return response.data;
  },

  async saveCase(caseId: string | number): Promise<void> {
    await apiClient.post(`/chatbot/cases/${caseId}/save/`);
  },

  async unsaveCase(caseId: string | number): Promise<void> {
    await apiClient.delete(`/chatbot/cases/${caseId}/save/`);
  },
};

const EMPTY_FILTERS: SearchFiltersResponse = {
  judges: [],
  courts: [],
  categories: [],
  legal_domains: [],
  outcomes: [],
  years: [],
};

export const useSearchCasesQuery = (params: SearchParams, enabled = true) => {
  return useQuery({
    queryKey: [...searchKeys.cases(), params],
    // metered: this is the user's search-results query, so it counts toward the
    // anonymous limit (the backend still excludes pagination & browse-all).
    queryFn: () => searchService.searchCases(params, { metered: true }),
    enabled,
    staleTime: 1000 * 60 * 5,
    placeholderData: {
      results: [],
      pagination: { page: 1, page_size: 10, total: 0 },
    },
  });
};

export const useSearchFiltersQuery = (enabled = true) => {
  return useQuery({
    queryKey: [...searchKeys.all, 'filters'],
    queryFn: () => searchService.getFilters(),
    enabled,
    staleTime: 1000 * 60 * 30,
    placeholderData: EMPTY_FILTERS,
  });
};

export const useGetCaseQuery = (caseId: string | null, enabled = true) => {
  return useQuery({
    queryKey: searchKeys.caseDetail(caseId || ''),
    queryFn: () =>
      caseId ? searchService.getCase(caseId) : Promise.reject('No case ID'),
    enabled: enabled && caseId !== null,
    staleTime: 1000 * 60 * 10,
  });
};

const CURRENT_YEAR = new Date().getFullYear();

export const useDashboardAllCasesQuery = (enabled = true) =>
  useQuery({
    queryKey: [...searchKeys.dashboard(), 'all-cases'],
    queryFn: () => searchService.searchCases({ page: 1, page_size: 1 }),
    enabled,
    staleTime: 1000 * 60 * 10,
  });

export const useDashboardCriminalQuery = (enabled = true) =>
  useQuery({
    queryKey: [...searchKeys.dashboard(), 'criminal'],
    queryFn: () =>
      searchService.searchCases({
        legal_domains: ['Criminal'],
        page: 1,
        page_size: 1,
      }),
    enabled,
    staleTime: 1000 * 60 * 10,
  });

export const useDashboardCivilQuery = (enabled = true) =>
  useQuery({
    queryKey: [...searchKeys.dashboard(), 'civil'],
    queryFn: () =>
      searchService.searchCases({
        legal_domains: ['Civil'],
        page: 1,
        page_size: 1,
      }),
    enabled,
    staleTime: 1000 * 60 * 10,
  });

export const useDashboardCurrentYearQuery = (enabled = true) =>
  useQuery({
    queryKey: [...searchKeys.dashboard(), 'current-year'],
    queryFn: () =>
      searchService.searchCases({
        years: [CURRENT_YEAR],
        page: 1,
        page_size: 1,
      }),
    enabled,
    staleTime: 1000 * 60 * 10,
  });

export const useDashboardRecentQuery = (enabled = true) =>
  useQuery({
    queryKey: [...searchKeys.dashboard(), 'recent'],
    queryFn: () =>
      searchService.searchCases({ page: 1, page_size: 5, sort: 'newest' }),
    enabled,
    staleTime: 1000 * 60 * 10,
  });

export const useDashboardFeaturedQuery = (enabled = true) =>
  useQuery({
    queryKey: [...searchKeys.dashboard(), 'featured'],
    // Rotating showcase: a fresh random sample from the whole corpus every
    // interval, so the browse view feels alive and surfaces the archive's
    // breadth — not the same three cases forever. Unmetered by design.
    queryFn: () =>
      searchService.searchCases({ page: 1, page_size: 3, sort: 'random' }),
    enabled,
    staleTime: 0,
    refetchInterval: 15_000,
    refetchIntervalInBackground: false,
  });

export const useDashboardTrendingQuery = (enabled = true) =>
  useQuery({
    queryKey: [...searchKeys.dashboard(), 'trending'],
    queryFn: () =>
      searchService.searchCases({ page: 1, page_size: 10, sort: 'newest' }),
    enabled,
    staleTime: 1000 * 60 * 10,
  });
