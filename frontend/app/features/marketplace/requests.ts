/**
 * Legal requests — the Contact surface (spec §40–§47).
 *
 * Everything here needs a token. This is the boundary where browsing turns
 * into a client relationship and the first place the API asks for a login, so
 * callers should gate on auth *before* rendering the form rather than letting
 * a 401 explain it afterwards.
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
  ClientLegalRequest,
  CreateLegalRequestPayload,
  InboxLegalRequest,
  LegalRequest,
  Paginated,
  RequestInboxResponse,
  RequestStatus,
} from '~/lib/types/marketplace';

import { marketplaceKeys } from './query-keys';

/**
 * A request is a live negotiation, so it goes stale fast — but there is no
 * push channel yet (no notification infrastructure exists backend-side), so
 * refetching on focus is the interim signal.
 */
const REQUEST_STALE_TIME = 1000 * 30;

export const requestService = {
  create: async (payload: CreateLegalRequestPayload) => {
    const { data } = await apiClient.post<ClientLegalRequest>(
      '/marketplace/requests/',
      payload
    );
    return data;
  },

  outbox: async (status?: RequestStatus, page = 1) => {
    const params = new URLSearchParams();
    if (status) params.set('status', status);
    if (page > 1) params.set('page', String(page));
    const { data } = await apiClient.get<Paginated<ClientLegalRequest>>(
      `/marketplace/requests/?${params}`
    );
    return data;
  },

  inbox: async (status?: RequestStatus, page = 1) => {
    const params = new URLSearchParams();
    if (status) params.set('status', status);
    if (page > 1) params.set('page', String(page));
    const { data } = await apiClient.get<RequestInboxResponse>(
      `/marketplace/requests/inbox/?${params}`
    );
    return data;
  },

  detail: async (id: string) => {
    const { data } = await apiClient.get<LegalRequest>(
      `/marketplace/requests/${id}/`
    );
    return data;
  },

  cancel: async (id: string) => {
    const { data } = await apiClient.post<ClientLegalRequest>(
      `/marketplace/requests/${id}/cancel/`,
      {}
    );
    return data;
  },

  accept: async (id: string, note?: string) => {
    const { data } = await apiClient.post<InboxLegalRequest>(
      `/marketplace/requests/${id}/accept/`,
      note ? { note } : {}
    );
    return data;
  },

  decline: async (id: string, note?: string) => {
    const { data } = await apiClient.post<InboxLegalRequest>(
      `/marketplace/requests/${id}/decline/`,
      note ? { note } : {}
    );
    return data;
  },
};

// ── Reads ───────────────────────────────────────────────────────────────────

export const useOutboxQuery = (
  status?: RequestStatus,
  page = 1,
  options?: Partial<UseQueryOptions<Paginated<ClientLegalRequest>>>
) =>
  useQuery({
    queryKey: marketplaceKeys.outbox(status, page),
    queryFn: () => requestService.outbox(status, page),
    staleTime: REQUEST_STALE_TIME,
    ...options,
  });

export const useInboxQuery = (
  status?: RequestStatus,
  page = 1,
  options?: Partial<UseQueryOptions<RequestInboxResponse>>
) =>
  useQuery({
    queryKey: marketplaceKeys.inbox(status, page),
    queryFn: () => requestService.inbox(status, page),
    staleTime: REQUEST_STALE_TIME,
    ...options,
  });

export const useLegalRequestQuery = (id?: string) =>
  useQuery({
    queryKey: marketplaceKeys.request(id ?? ''),
    queryFn: () => requestService.detail(id as string),
    enabled: Boolean(id),
    staleTime: REQUEST_STALE_TIME,
  });

// ── Writes ──────────────────────────────────────────────────────────────────

/**
 * Turn the two failure modes the send form can actually hit into sentences a
 * client can act on. Everything else falls through to the API's own message,
 * which the backend writes in plain language already.
 */
const sendErrorMessage = (error: unknown) => {
  if (axios.isAxiosError(error) && error.response?.status === 409) {
    return 'You already have a pending request with this professional. Wait for a reply, or cancel it first.';
  }
  return getApiErrorMessage(
    error,
    'Your request could not be sent. Please try again.'
  );
};

export const useSendLegalRequestMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: CreateLegalRequestPayload) => {
      try {
        return await requestService.create(payload);
      } catch (error) {
        throw new Error(sendErrorMessage(error));
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: marketplaceKeys.requests() });
    },
  });
};

export const useCancelRequestMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (id: string) => {
      try {
        return await requestService.cancel(id);
      } catch (error) {
        throw new Error(
          getApiErrorMessage(error, 'That request could not be withdrawn.')
        );
      }
    },
    onSuccess: (data) => {
      queryClient.setQueryData(marketplaceKeys.request(data.id), data);
      queryClient.invalidateQueries({ queryKey: marketplaceKeys.requests() });
    },
  });
};

/**
 * Accept and decline share a shape and a race: the backend answers `409` if the
 * request already has a decision, which is what a second tab looks like. Say so
 * rather than reporting a generic failure — the user's mental model is that
 * they just clicked a live button.
 */
const useRespondMutation = (action: 'accept' | 'decline') => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ id, note }: { id: string; note?: string }) => {
      try {
        return await requestService[action](id, note);
      } catch (error) {
        if (axios.isAxiosError(error) && error.response?.status === 409) {
          throw new Error(
            'This request already has a decision — it may have been answered in another tab, or withdrawn by the client.'
          );
        }
        throw new Error(
          getApiErrorMessage(error, 'That response could not be recorded.')
        );
      }
    },
    onSuccess: (data) => {
      queryClient.setQueryData(marketplaceKeys.request(data.id), data);
      queryClient.invalidateQueries({ queryKey: marketplaceKeys.requests() });
    },
  });
};

export const useAcceptRequestMutation = () => useRespondMutation('accept');
export const useDeclineRequestMutation = () => useRespondMutation('decline');
