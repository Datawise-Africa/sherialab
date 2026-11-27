import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';
import type {
  LegalSearchParams,
  LegalSearchResponse,
  LegalSearchResult,
  ResearchProject,
} from '~/lib/types/research';
import { researchKeys } from './query-keys';

const join = (values?: ReadonlyArray<string | number>) =>
  values?.length ? values.join(',') : undefined;

export const researchService = {
  async search(params: LegalSearchParams): Promise<LegalSearchResponse> {
    const response = await apiClient.get<LegalSearchResponse>(
      '/chatbot/search/legal/',
      {
        params: {
          ...params,
          source_types: join(params.source_types),
          courts: join(params.courts),
          judges: join(params.judges),
          categories: join(params.categories),
          legal_domains: join(params.legal_domains),
          outcomes: join(params.outcomes),
          years: join(params.years),
          chapters: join(params.chapters),
          instruments: join(params.instruments),
          instrument_types: join(params.instrument_types),
          statuses: join(params.statuses),
          provision_types: join(params.provision_types),
        },
        headers: { 'X-Search-Intent': 'user' },
      }
    );
    return response.data;
  },

  async source(type: string, id: string): Promise<LegalSearchResult> {
    const response = await apiClient.get<LegalSearchResult>(
      `/chatbot/sources/${type}/${id}/`
    );
    return response.data;
  },

  async projects(): Promise<ResearchProject[]> {
    const response = await apiClient.get<ResearchProject[]>(
      '/chatbot/research/projects/'
    );
    return response.data;
  },

  async project(id: string): Promise<ResearchProject> {
    const response = await apiClient.get<ResearchProject>(
      `/chatbot/research/projects/${id}/`
    );
    return response.data;
  },
};

export function useLegalSearch(params: LegalSearchParams, enabled = true) {
  return useQuery({
    queryKey: researchKeys.search(params),
    queryFn: () => researchService.search(params),
    enabled,
    placeholderData: keepPreviousData,
    staleTime: 5 * 60 * 1000,
  });
}

export function useLegalSource(type: string | null, id: string | null) {
  return useQuery({
    queryKey: researchKeys.source(type ?? '', id ?? ''),
    queryFn: () => researchService.source(type!, id!),
    enabled: Boolean(type && id),
    staleTime: 10 * 60 * 1000,
  });
}

export function useResearchProjects(enabled = true) {
  return useQuery({
    queryKey: researchKeys.projects(),
    queryFn: researchService.projects,
    enabled,
    staleTime: 60 * 1000,
  });
}

export function useResearchProject(id: string | null, enabled = true) {
  return useQuery({
    queryKey: researchKeys.project(id ?? ''),
    queryFn: () => researchService.project(id!),
    enabled: enabled && Boolean(id),
  });
}
