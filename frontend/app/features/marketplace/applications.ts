/**
 * Join applications — the professional's front door and the reviewer's queue.
 *
 * The only unauthenticated write in the marketplace: an advocate or firm
 * applies before they have an account, and an administrator's approval is what
 * creates one. Nothing an applicant submits is public until that happens, so
 * the open endpoint is safe.
 *
 * Approval emails a single-use set-password link rather than a password, which
 * is why `activate` lives here too: it is the last step of applying, not a
 * password reset.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiClient } from '~/lib/api/client';
import type {
  ApplicationDecisionPayload,
  ApplicationDetail,
  ApplicationPayload,
  ApplicationQueueEntry,
  ApplicationReceipt,
  ApplicationStatus,
  ApplicantType,
  Paginated,
} from '~/lib/types/marketplace';

import { marketplaceKeys } from './query-keys';
import axios from 'axios';
import { normalizeUser, type RawUser } from '~/lib/schema/auth.schema';
import { setAuth } from '~/store/slices/auth-slice';
import { useAppDispatch } from '~/store/hooks';

export interface ApplicationQueueFilters {
  status?: ApplicationStatus[];
  type?: ApplicantType;
  search?: string;
}

export const applicationService = {
  submit: async (payload: ApplicationPayload) => {
    const { data } = await apiClient.post<ApplicationReceipt>(
      '/marketplace/applications/',
      payload
    );
    return data;
  },

  /** Progress lookup by the reference from the acknowledgement email. */
  status: async (id: string) => {
    const { data } = await apiClient.get<ApplicationReceipt>(
      `/marketplace/applications/${id}/`
    );
    return data;
  },

  activate: async (input: { uid: string; token: string; password: string }) => {
    // Through `/session`, not the API client: the activation link is proof
    // enough to sign them in, and routing it here means the tokens stop at the
    // server and land in the cookie like every other way in.
    const { data } = await axios.post<{
      detail?: string;
      email?: string;
      user?: RawUser;
    }>('/session', { intent: 'activate', ...input }, { withCredentials: true });
    return data;
  },

  queue: async (filters: ApplicationQueueFilters = {}) => {
    const params = new URLSearchParams();
    for (const status of filters.status ?? []) params.append('status', status);
    if (filters.type) params.set('type', filters.type);
    if (filters.search) params.set('search', filters.search);

    const { data } = await apiClient.get<Paginated<ApplicationQueueEntry>>(
      '/marketplace/admin/applications/',
      { params }
    );
    return data;
  },

  detail: async (id: string) => {
    const { data } = await apiClient.get<ApplicationDetail>(
      `/marketplace/admin/applications/${id}/`
    );
    return data;
  },

  decide: async (id: string, payload: ApplicationDecisionPayload) => {
    const { data } = await apiClient.post<ApplicationDetail>(
      `/marketplace/admin/applications/${id}/`,
      payload
    );
    return data;
  },
};

// ── Applicant-facing ────────────────────────────────────────────────────────

export const useSubmitApplicationMutation = () =>
  useMutation({
    mutationFn: applicationService.submit,
  });

export const useApplicationStatusQuery = (id: string | undefined) =>
  useQuery({
    queryKey: marketplaceKeys.application(id ?? ''),
    queryFn: () => applicationService.status(id!),
    enabled: Boolean(id),
  });

export const useActivateAccountMutation = () => {
  const dispatch = useAppDispatch();

  return useMutation({
    mutationFn: applicationService.activate,
    onSuccess: (data) => {
      if (data.user) dispatch(setAuth({ user: normalizeUser(data.user) }));
    },
  });
};

// ── Reviewer-facing ─────────────────────────────────────────────────────────

export const useApplicationQueueQuery = (
  filters: ApplicationQueueFilters = {},
  enabled = true
) =>
  useQuery({
    queryKey: marketplaceKeys.applicationQueue(filters),
    queryFn: () => applicationService.queue(filters),
    enabled,
  });

export const useApplicationDetailQuery = (id: string | null) =>
  useQuery({
    queryKey: marketplaceKeys.application(id ?? ''),
    queryFn: () => applicationService.detail(id!),
    enabled: Boolean(id),
  });

/**
 * Approve or reject.
 *
 * Invalidates the whole application space rather than one row: approving
 * creates a profile that now belongs in the public directories and the
 * moderation counters, so a narrower invalidation would leave those stale.
 */
export const useApplicationDecisionMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      id,
      ...payload
    }: ApplicationDecisionPayload & { id: string }) =>
      applicationService.decide(id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: marketplaceKeys.applications(),
      });
      queryClient.invalidateQueries({ queryKey: marketplaceKeys.discovery() });
    },
  });
};
