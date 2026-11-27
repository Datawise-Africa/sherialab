/**
 * The advocate's own profile — the dashboard's read/write surface.
 *
 * This used to drive a six-step wizard that PATCHed one resource per step.
 * The wizard is gone: a profile now exists only because an administrator
 * approved a join application (see `applications.ts`), so there is nothing
 * here that creates or submits one — only the GET the dashboard renders and
 * the PATCH it saves.
 *
 * Identity, credential and practice areas are read-only server-side, so a
 * PATCH carrying them succeeds and silently changes nothing. The dashboard
 * therefore renders them as fixed rather than offering inputs.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import axios from 'axios';
import { apiClient } from '~/lib/api/client';
import { getApiErrorMessage } from '~/lib/api/errors';
import type {
  LawyerProfilePatch,
  MyLawyerProfile,
  TaxonomyTerm,
} from '~/lib/types/marketplace';

import { marketplaceKeys } from './query-keys';

const myProfileKey = [...marketplaceKeys.all, 'me', 'lawyer-profile'] as const;

export const onboardingService = {
  get: async () => {
    const { data } = await apiClient.get<MyLawyerProfile>(
      '/marketplace/lawyers/me/'
    );
    return data;
  },

  patch: async (payload: LawyerProfilePatch) => {
    const { data } = await apiClient.patch<MyLawyerProfile>(
      '/marketplace/lawyers/me/',
      payload
    );
    return data;
  },
};

// ── Reference data ──────────────────────────────────────────────────────────

export const usePositionsQuery = () =>
  useQuery({
    queryKey: marketplaceKeys.positions(),
    queryFn: async () => {
      const { data } = await apiClient.get<TaxonomyTerm[]>(
        '/marketplace/positions/'
      );
      return data;
    },
    staleTime: 1000 * 60 * 30,
  });

// ── The profile ─────────────────────────────────────────────────────────────

/**
 * `null` means "signed in but has no advocate profile yet" — a 404 here is the
 * normal answer for a client, not an error — it is how the dashboard tells an
 * ordinary account apart from an approved advocate.
 */
export const useMyLawyerOnboardingQuery = (enabled = true) =>
  useQuery({
    queryKey: myProfileKey,
    queryFn: async () => {
      try {
        return await onboardingService.get();
      } catch (error) {
        if (axios.isAxiosError(error) && error.response?.status === 404) {
          return null;
        }
        throw error;
      }
    },
    enabled,
    // A 404 is already turned into `null` above, so anything reaching here is a
    // genuine failure worth one more attempt — a single dropped request used to
    // leave the dashboard claiming the advocate had no profile. 401 and 403 are
    // excluded: the client's interceptor already refreshes and retries a 401,
    // and a 403 will not change by asking again.
    retry: (failureCount, error) => {
      const status = axios.isAxiosError(error)
        ? error.response?.status
        : undefined;
      if (status === 401 || status === 403 || status === 404) return false;
      return failureCount < 2;
    },
    staleTime: 1000 * 30,
  });

const useProfileWriter = <TArgs>(
  fn: (args: TArgs) => Promise<MyLawyerProfile>,
  fallback: string
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (args: TArgs) => {
      try {
        return await fn(args);
      } catch (error) {
        throw new Error(getApiErrorMessage(error, fallback));
      }
    },
    // The response is the fresh profile, checklist included — seed the cache
    // with it rather than triggering another round trip.
    onSuccess: (data) => queryClient.setQueryData(myProfileKey, data),
  });
};

export const useUpdateLawyerProfileMutation = () =>
  useProfileWriter<LawyerProfilePatch>(
    (payload) => onboardingService.patch(payload),
    'Those changes could not be saved.'
  );
