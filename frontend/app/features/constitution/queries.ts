/**
 * Constitution data-access — article search/filter service + platform stats.
 *
 * Backed by the public endpoints `/chatbot/search/constitution/` and
 * `/chatbot/stats/`. Everything shown from these is counted live from the
 * database — the landing page and Constitution page must never invent
 * numbers.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';

export interface ConstitutionArticle {
  id: number;
  article_number: number;
  title: string;
  chapter: string;
  text: string;
}

export interface ChapterFacet {
  value: string;
  count: number;
  first_article: number;
}

export interface ConstitutionSearchParams {
  q?: string;
  chapter?: string;
  page?: number;
  page_size?: number;
}

export interface ConstitutionResponse {
  results: ConstitutionArticle[];
  pagination: {
    page: number;
    page_size: number;
    total: number;
    total_pages: number;
  };
  facets: { chapters: ChapterFacet[] };
}

export interface PlatformStats {
  cases: number;
  constitution_articles: number;
  courts: number;
  legal_domains: number;
  years: { from: number | null; to: number | null };
}

export const constitutionService = {
  async search(
    params: ConstitutionSearchParams = {}
  ): Promise<ConstitutionResponse> {
    const response = await apiClient.get<ConstitutionResponse>(
      '/chatbot/search/constitution/',
      { params }
    );
    return response.data;
  },

  async stats(): Promise<PlatformStats> {
    const response = await apiClient.get<PlatformStats>('/chatbot/stats/');
    return response.data;
  },
};

export const constitutionKeys = {
  all: ['constitution'] as const,
  search: (params: ConstitutionSearchParams) =>
    [...constitutionKeys.all, 'search', params] as const,
  stats: ['platform-stats'] as const,
};

export function useConstitutionSearch(params: ConstitutionSearchParams) {
  return useQuery({
    queryKey: constitutionKeys.search(params),
    queryFn: () => constitutionService.search(params),
    placeholderData: keepPreviousData,
    staleTime: 5 * 60 * 1000, // the Constitution does not change mid-session
  });
}

export function usePlatformStats(initialData?: PlatformStats) {
  return useQuery({
    queryKey: constitutionKeys.stats,
    queryFn: () => constitutionService.stats(),
    staleTime: 5 * 60 * 1000,
    // Handed in by a route loader where one has already fetched this on the
    // server — without it the first render has no numbers and the page shifts
    // when they arrive.
    initialData,
  });
}
