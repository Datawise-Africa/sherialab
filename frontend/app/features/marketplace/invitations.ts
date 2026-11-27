/**
 * Past-client review invitations (spec §61–§65).
 *
 * Two halves that barely share anything:
 *
 * - the **professional's** side is authenticated and is the only place a token
 *   ever appears, inside `invite_url`
 * - the **invitee's** side is completely anonymous, addressed by token, and
 *   must never send an auth header — a past client has no account
 *
 * The second half is why these calls do not all go through `apiClient`'s
 * authenticated path unexamined: an expired session must not turn a public
 * review form into a 401.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import axios from 'axios';
import { apiClient } from '~/lib/api/client';
import { getApiErrorMessage } from '~/lib/api/errors';
import type {
  CreateInvitationPayload,
  Paginated,
  PublicInvitation,
  ReviewInvitation,
} from '~/lib/types/marketplace';

import { marketplaceKeys } from './query-keys';

const invitationKeys = {
  root: () => [...marketplaceKeys.all, 'invitations'] as const,
  list: (firmId?: string) =>
    [...marketplaceKeys.all, 'invitations', firmId ?? 'me'] as const,
  public: (token: string) =>
    [...marketplaceKeys.all, 'invitation-token', token] as const,
};

export const invitationService = {
  list: async (firmId?: string) => {
    const params = new URLSearchParams();
    if (firmId) params.set('firm', firmId);
    const { data } = await apiClient.get<Paginated<ReviewInvitation>>(
      `/marketplace/invitations/?${params}`
    );
    return data;
  },

  create: async (payload: CreateInvitationPayload) => {
    const { data } = await apiClient.post<ReviewInvitation>(
      '/marketplace/invitations/',
      payload
    );
    return data;
  },

  revoke: async (id: string) => {
    const { data } = await apiClient.post<ReviewInvitation>(
      `/marketplace/invitations/${id}/revoke/`,
      {}
    );
    return data;
  },

  /** Anonymous — the token in the path is the whole credential. */
  publicDetail: async (token: string) => {
    const { data } = await apiClient.get<PublicInvitation>(
      `/marketplace/invitations/${token}/`
    );
    return data;
  },

  submitReview: async (
    token: string,
    payload: { rating: number; comment: string }
  ) => {
    const { data } = await apiClient.post<{ detail: string }>(
      `/marketplace/invitations/${token}/review/`,
      payload
    );
    return data;
  },
};

// ── Professional side ───────────────────────────────────────────────────────

export const useInvitationsQuery = (firmId?: string, enabled = true) =>
  useQuery({
    queryKey: invitationKeys.list(firmId),
    queryFn: () => invitationService.list(firmId),
    enabled,
    retry: false,
    staleTime: 1000 * 30,
  });

/**
 * The two rejections worth their own sentence. A 409 means they already
 * invited that address and are about to nag someone; a 429 means they have hit
 * the daily ceiling. Both are the abuse controls working, not failures.
 */
const invitationErrorMessage = (error: unknown) => {
  if (axios.isAxiosError(error)) {
    if (error.response?.status === 409) {
      return 'You already have a pending invitation for that email address. Wait for them to reply, or withdraw it first.';
    }
    if (error.response?.status === 429) {
      return 'You have reached the daily invitation limit. Try again tomorrow.';
    }
  }
  return getApiErrorMessage(error, 'That invitation could not be sent.');
};

export const useCreateInvitationMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: CreateInvitationPayload) => {
      try {
        return await invitationService.create(payload);
      } catch (error) {
        throw new Error(invitationErrorMessage(error));
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: invitationKeys.root() });
    },
  });
};

export const useRevokeInvitationMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (id: string) => {
      try {
        return await invitationService.revoke(id);
      } catch (error) {
        throw new Error(
          getApiErrorMessage(error, 'That invitation could not be withdrawn.')
        );
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: invitationKeys.root() });
    },
  });
};

// ── Invitee side (anonymous) ────────────────────────────────────────────────

/**
 * A spent, revoked, expired or simply wrong token all come back 404 and are
 * indistinguishable by design — so there is one "this link isn't valid"
 * outcome to render, never a diagnosis.
 */
export const usePublicInvitationQuery = (token?: string) =>
  useQuery({
    queryKey: invitationKeys.public(token ?? ''),
    queryFn: () => invitationService.publicDetail(token as string),
    enabled: Boolean(token),
    retry: false,
    staleTime: 1000 * 60,
  });

export const useSubmitInvitedReviewMutation = (token?: string) =>
  useMutation({
    mutationFn: async (payload: { rating: number; comment: string }) => {
      try {
        return await invitationService.submitReview(token as string, payload);
      } catch (error) {
        if (axios.isAxiosError(error) && error.response?.status === 404) {
          throw new Error(
            'This invitation link is no longer valid. It may already have been used, or it may have expired.'
          );
        }
        throw new Error(
          getApiErrorMessage(error, 'Your review could not be submitted.')
        );
      }
    },
  });
