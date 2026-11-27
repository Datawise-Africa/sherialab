/**
 * Reviews and ratings (spec §53–§60).
 *
 * Two rules from the backend shape everything here:
 *
 * 1. **You submit the engagement, not the professional.** The lawyer or firm is
 *    read off the request row, so a payload cannot aim a rating at someone the
 *    client never dealt with. Never send `lawyer`/`firm` — it is ignored.
 * 2. **Reporting flags a review; it does not hide it.** The status becomes
 *    `reported`, which is still public and still counts towards the rating.
 *    The UI has to say so, or professionals will expect a takedown.
 */

import {
  useMutation,
  useQuery,
  useQueryClient,
  type UseQueryOptions,
} from '@tanstack/react-query';
import axios from 'axios';
import { apiClient } from '~/lib/api/client';
import { getApiErrorMessage } from '~/lib/api/errors';
import type {
  CreateReviewPayload,
  EligibleEngagement,
  MyReview,
  Paginated,
  ReviewReportReason,
} from '~/lib/types/marketplace';

import { marketplaceKeys } from './query-keys';

export const REVIEW_REPORT_REASONS: {
  value: ReviewReportReason;
  label: string;
}[] = [
  { value: 'not_a_client', label: 'This person was never my client' },
  { value: 'false_claim', label: 'It makes a false claim' },
  { value: 'confidential', label: 'It discloses confidential information' },
  { value: 'abusive', label: 'It is abusive' },
  { value: 'spam', label: 'It is spam' },
  { value: 'other', label: 'Something else' },
];

export const reviewService = {
  /** Returns a bare array, not a paginated envelope. */
  eligible: async () => {
    const { data } = await apiClient.get<EligibleEngagement[]>(
      '/marketplace/reviews/eligible/'
    );
    return data;
  },

  mine: async (page = 1) => {
    const params = new URLSearchParams();
    if (page > 1) params.set('page', String(page));
    const { data } = await apiClient.get<Paginated<MyReview>>(
      `/marketplace/reviews/?${params}`
    );
    return data;
  },

  create: async (payload: CreateReviewPayload) => {
    const { data } = await apiClient.post<MyReview>(
      '/marketplace/reviews/',
      payload
    );
    return data;
  },

  update: async (id: string, payload: { rating: number; comment: string }) => {
    const { data } = await apiClient.patch<MyReview>(
      `/marketplace/reviews/${id}/`,
      payload
    );
    return data;
  },

  remove: async (id: string) => {
    await apiClient.delete(`/marketplace/reviews/${id}/`);
  },

  report: async (id: string, reason: ReviewReportReason, note?: string) => {
    const { data } = await apiClient.post<{ detail: string }>(
      `/marketplace/reviews/${id}/report/`,
      note ? { reason, note } : { reason }
    );
    return data;
  },
};

// ── Ownership ───────────────────────────────────────────────────────────────

/**
 * "Am I the professional being reviewed?" — needed to decide whether to offer
 * the report action on a public profile.
 *
 * A user with no professional profile gets a 404 here, which is the normal
 * answer for a plain client rather than an error worth retrying or surfacing.
 */
export const useMyLawyerProfileQuery = (enabled = true) =>
  useQuery({
    queryKey: [...marketplaceKeys.all, 'me', 'lawyer'] as const,
    queryFn: async () => {
      try {
        const { data } = await apiClient.get<{ id: string }>(
          '/marketplace/lawyers/me/'
        );
        return data;
      } catch (error) {
        if (axios.isAxiosError(error) && error.response?.status === 404) {
          return null;
        }
        throw error;
      }
    },
    enabled,
    retry: false,
    staleTime: 1000 * 60 * 5,
  });

// `useMyFirmsQuery` lives in ./firm-onboarding — the firm-admin check on a
// public profile and the management screens want the same cached answer.

// ── Reads ───────────────────────────────────────────────────────────────────

export const useEligibleEngagementsQuery = (
  options?: Partial<UseQueryOptions<EligibleEngagement[]>>
) =>
  useQuery({
    queryKey: marketplaceKeys.eligibleEngagements(),
    queryFn: reviewService.eligible,
    staleTime: 1000 * 60,
    ...options,
  });

export const useMyReviewsQuery = (page = 1) =>
  useQuery({
    queryKey: marketplaceKeys.myReviewList(page),
    queryFn: () => reviewService.mine(page),
    staleTime: 1000 * 60,
  });

// ── Writes ──────────────────────────────────────────────────────────────────

/**
 * Aggregates recalculate on every change, and the eligible list shrinks once an
 * engagement is reviewed — so a write has to clear the profile caches too, not
 * just the review lists.
 */
const invalidateAfterReviewWrite = (
  queryClient: ReturnType<typeof useQueryClient>
) => {
  queryClient.invalidateQueries({ queryKey: marketplaceKeys.myReviews() });
  queryClient.invalidateQueries({
    queryKey: marketplaceKeys.eligibleEngagements(),
  });
  queryClient.invalidateQueries({ queryKey: marketplaceKeys.all });
};

export const useCreateReviewMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: CreateReviewPayload) => {
      try {
        return await reviewService.create(payload);
      } catch (error) {
        if (axios.isAxiosError(error) && error.response?.status === 409) {
          throw new Error('You have already reviewed this engagement.');
        }
        throw new Error(
          getApiErrorMessage(error, 'That review could not be published.')
        );
      }
    },
    onSuccess: () => invalidateAfterReviewWrite(queryClient),
  });
};

export const useUpdateReviewMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      id,
      rating,
      comment,
    }: {
      id: string;
      rating: number;
      comment: string;
    }) => {
      try {
        return await reviewService.update(id, { rating, comment });
      } catch (error) {
        throw new Error(
          getApiErrorMessage(error, 'That review could not be updated.')
        );
      }
    },
    onSuccess: () => invalidateAfterReviewWrite(queryClient),
  });
};

export const useDeleteReviewMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (id: string) => {
      try {
        await reviewService.remove(id);
      } catch (error) {
        throw new Error(
          getApiErrorMessage(error, 'That review could not be deleted.')
        );
      }
    },
    onSuccess: () => invalidateAfterReviewWrite(queryClient),
  });
};

/**
 * A professional flagging a review about them. `409` means they already
 * reported this one — worth saying plainly, since the button looks live.
 */
export const useReportReviewMutation = () =>
  useMutation({
    mutationFn: async ({
      id,
      reason,
      note,
    }: {
      id: string;
      reason: ReviewReportReason;
      note?: string;
    }) => {
      try {
        return await reviewService.report(id, reason, note);
      } catch (error) {
        if (axios.isAxiosError(error) && error.response?.status === 409) {
          throw new Error(
            'You have already reported this review. Our team is looking at it.'
          );
        }
        throw new Error(
          getApiErrorMessage(error, 'That report could not be sent.')
        );
      }
    },
  });
