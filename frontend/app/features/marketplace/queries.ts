/**
 * Marketplace data-access — service functions + React Query read hooks.
 *
 * Everything here is public: discovery is deliberately open, and the sign-in
 * prompt lives at Contact, not at search. No hook in this file requires a token.
 */

import { useQuery } from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';
import type {
  County,
  FirmProfile,
  LawyerProfile,
  MarketplaceFilters,
  MarketplaceSearchResponse,
  PracticeArea,
  ReviewListResponse,
  Specialization,
  TaxonomyTerm,
  VerificationDocumentType,
} from '~/lib/types/marketplace';

import { marketplaceKeys } from './query-keys';

/** Reference data changes rarely and is fetched on nearly every page. */
const TAXONOMY_STALE_TIME = 1000 * 60 * 30;
const PROFILE_STALE_TIME = 1000 * 60 * 5;

/**
 * Turn the filter object into query params.
 *
 * Repeatable params are emitted once per value (`?county=a&county=b`), which is
 * what the backend reads as OR-within-a-filter. Empty strings and `undefined`
 * are dropped rather than sent blank — a tri-state filter must be *absent* to
 * mean "no opinion", and sending `remote=` would read as false.
 */
export const buildSearchParams = (filters: MarketplaceFilters) => {
  const params = new URLSearchParams();

  if (filters.q) params.set('q', filters.q);
  if (filters.type !== 'all') params.set('type', filters.type);
  if (filters.city) params.set('city', filters.city);
  if (filters.sort !== 'relevance') params.set('sort', filters.sort);
  if (filters.page > 1) params.set('page', String(filters.page));
  if (filters.remote !== undefined)
    params.set('remote', String(filters.remote));
  if (filters.verified !== undefined)
    params.set('verified', String(filters.verified));
  if (filters.min_rating !== undefined) {
    params.set('min_rating', String(filters.min_rating));
  }

  for (const slug of filters.practice_area)
    params.append('practice_area', slug);
  for (const slug of filters.specialization)
    params.append('specialization', slug);
  for (const slug of filters.county) params.append('county', slug);
  for (const slug of filters.language) params.append('language', slug);

  return params;
};

export const marketplaceService = {
  // ── Reference data ────────────────────────────────────────────────────────

  async getPracticeAreas(withSpecializations = false): Promise<PracticeArea[]> {
    const { data } = await apiClient.get<PracticeArea[]>(
      '/marketplace/practice-areas/',
      withSpecializations
        ? { params: { include: 'specializations' } }
        : undefined
    );
    return data;
  },

  async getSpecializations(practiceArea?: string): Promise<Specialization[]> {
    const { data } = await apiClient.get<Specialization[]>(
      '/marketplace/specializations/',
      practiceArea ? { params: { practice_area: practiceArea } } : undefined
    );
    return data;
  },

  async getLanguages(): Promise<TaxonomyTerm[]> {
    const { data } = await apiClient.get<TaxonomyTerm[]>(
      '/marketplace/languages/'
    );
    return data;
  },

  async getCounties(): Promise<County[]> {
    const { data } = await apiClient.get<County[]>('/marketplace/counties/');
    return data;
  },

  async getPositions(): Promise<TaxonomyTerm[]> {
    const { data } = await apiClient.get<TaxonomyTerm[]>(
      '/marketplace/positions/'
    );
    return data;
  },

  async getDocumentTypes(
    appliesTo?: 'lawyer' | 'firm'
  ): Promise<VerificationDocumentType[]> {
    const { data } = await apiClient.get<VerificationDocumentType[]>(
      '/marketplace/verification-document-types/',
      appliesTo ? { params: { applies_to: appliesTo } } : undefined
    );
    return data;
  },

  // ── Discovery ─────────────────────────────────────────────────────────────

  async search(
    filters: MarketplaceFilters
  ): Promise<MarketplaceSearchResponse> {
    const { data } = await apiClient.get<MarketplaceSearchResponse>(
      '/marketplace/search/',
      { params: buildSearchParams(filters) }
    );
    return data;
  },

  async getLawyer(id: string): Promise<LawyerProfile> {
    const { data } = await apiClient.get<LawyerProfile>(
      `/marketplace/lawyers/${id}/`
    );
    return data;
  },

  async getFirm(id: string): Promise<FirmProfile> {
    const { data } = await apiClient.get<FirmProfile>(
      `/marketplace/firms/${id}/`
    );
    return data;
  },

  async getReviews(
    type: 'lawyer' | 'firm',
    id: string,
    page = 1
  ): Promise<ReviewListResponse> {
    const { data } = await apiClient.get<ReviewListResponse>(
      `/marketplace/${type === 'lawyer' ? 'lawyers' : 'firms'}/${id}/reviews/`,
      { params: { page } }
    );
    return data;
  },
};

// ── Reference data hooks ────────────────────────────────────────────────────

export const usePracticeAreasQuery = (withSpecializations = false) =>
  useQuery({
    queryKey: marketplaceKeys.practiceAreas(withSpecializations),
    queryFn: () => marketplaceService.getPracticeAreas(withSpecializations),
    staleTime: TAXONOMY_STALE_TIME,
  });

export const useSpecializationsQuery = (practiceArea?: string) =>
  useQuery({
    queryKey: marketplaceKeys.specializations(practiceArea),
    queryFn: () => marketplaceService.getSpecializations(practiceArea),
    staleTime: TAXONOMY_STALE_TIME,
  });

export const useLanguagesQuery = () =>
  useQuery({
    queryKey: marketplaceKeys.languages(),
    queryFn: () => marketplaceService.getLanguages(),
    staleTime: TAXONOMY_STALE_TIME,
  });

export const useCountiesQuery = () =>
  useQuery({
    queryKey: marketplaceKeys.counties(),
    queryFn: () => marketplaceService.getCounties(),
    staleTime: TAXONOMY_STALE_TIME,
  });

// ── Discovery hooks ─────────────────────────────────────────────────────────

export const useMarketplaceSearchQuery = (
  filters: MarketplaceFilters,
  enabled = true
) =>
  useQuery({
    queryKey: marketplaceKeys.search(filters),
    queryFn: () => marketplaceService.search(filters),
    enabled,
    staleTime: 1000 * 60 * 2,
    // Keeps the previous page on screen while the next one loads, so paging
    // and filtering do not blank the results area on every keystroke.
    placeholderData: (previous) => previous,
  });

export const useLawyerProfileQuery = (id: string | undefined) =>
  useQuery({
    queryKey: marketplaceKeys.lawyer(id ?? ''),
    queryFn: () => marketplaceService.getLawyer(id as string),
    enabled: Boolean(id),
    staleTime: PROFILE_STALE_TIME,
  });

export const useFirmProfileQuery = (id: string | undefined) =>
  useQuery({
    queryKey: marketplaceKeys.firm(id ?? ''),
    queryFn: () => marketplaceService.getFirm(id as string),
    enabled: Boolean(id),
    staleTime: PROFILE_STALE_TIME,
  });

export const useProfileReviewsQuery = (
  type: 'lawyer' | 'firm',
  id: string | undefined,
  page = 1
) =>
  useQuery({
    queryKey: marketplaceKeys.reviews(type, id ?? '', page),
    queryFn: () => marketplaceService.getReviews(type, id as string, page),
    enabled: Boolean(id),
    staleTime: PROFILE_STALE_TIME,
    placeholderData: (previous) => previous,
  });
