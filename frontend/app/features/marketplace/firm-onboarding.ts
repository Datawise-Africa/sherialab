/**
 * Firm onboarding and membership (spec §23–§32).
 *
 * Structurally different from the lawyer wizard in one way that shapes
 * everything: a firm is addressed by **id, not `me`**. One person can
 * administer several firms, and authority comes from membership rather than
 * from the account — so every call here carries a firm id, and the first thing
 * the UI does is ask `GET /firms/mine/` which firms it may manage at all.
 *
 * The per-step PATCH pattern and the live `submission_errors` checklist are
 * identical to the lawyer flow.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import axios from 'axios';
import { apiClient } from '~/lib/api/client';
import { getApiErrorMessage } from '~/lib/api/errors';
import type {
  FirmMemberRole,
  FirmMembershipEntry,
  FirmOfficeEntry,
  FirmOfficePayload,
  FirmPatch,
  FirmRosterRequest,
  FirmRosterRequestPayload,
  MyFirm,
} from '~/lib/types/marketplace';

import { marketplaceKeys } from './query-keys';

const myFirmsKey = [...marketplaceKeys.all, 'me', 'firms'] as const;
const firmKey = (id: string) =>
  [...marketplaceKeys.all, 'me', 'firm', id] as const;
const rosterRequestsKey = (id: string) =>
  [...marketplaceKeys.all, 'me', 'firm', id, 'roster-requests'] as const;

export const FIRM_MEMBER_ROLES: { value: FirmMemberRole; label: string }[] = [
  { value: 'firm_admin', label: 'Firm administrator' },
  { value: 'partner', label: 'Partner' },
  { value: 'senior_associate', label: 'Senior associate' },
  { value: 'associate', label: 'Associate' },
  { value: 'advocate', label: 'Advocate' },
  { value: 'staff', label: 'Staff' },
];

export const firmService = {
  mine: async () => {
    const { data } = await apiClient.get<FirmMembershipEntry[]>(
      '/marketplace/firms/mine/'
    );
    return data;
  },

  manage: async (firmId: string) => {
    const { data } = await apiClient.get<MyFirm>(
      `/marketplace/firms/${firmId}/manage/`
    );
    return data;
  },

  patch: async (firmId: string, payload: FirmPatch) => {
    const { data } = await apiClient.patch<MyFirm>(
      `/marketplace/firms/${firmId}/manage/`,
      payload
    );
    return data;
  },

  rosterRequests: async (firmId: string) => {
    const { data } = await apiClient.get<FirmRosterRequest[]>(
      `/marketplace/firms/${firmId}/roster-requests/`
    );
    return data;
  },

  requestRosterAdvocate: async (
    firmId: string,
    payload: FirmRosterRequestPayload
  ) => {
    const { data } = await apiClient.post<FirmRosterRequest>(
      `/marketplace/firms/${firmId}/roster-requests/`,
      payload
    );
    return data;
  },

  addOffice: async (firmId: string, payload: FirmOfficePayload) => {
    const { data } = await apiClient.post<FirmOfficeEntry>(
      `/marketplace/firms/${firmId}/offices/`,
      payload
    );
    return data;
  },

  removeOffice: async (firmId: string, officeId: number) => {
    await apiClient.delete(`/marketplace/firms/${firmId}/offices/${officeId}/`);
  },

  addMember: async (
    firmId: string,
    payload: { email: string; role: FirmMemberRole; title?: string }
  ) => {
    const { data } = await apiClient.post(
      `/marketplace/firms/${firmId}/members/`,
      payload
    );
    return data;
  },

  /** Deactivates rather than deletes, preserving who was here for past matters. */
  removeMember: async (firmId: string, memberId: number) => {
    await apiClient.delete(`/marketplace/firms/${firmId}/members/${memberId}/`);
  },
};

// ── Reads ───────────────────────────────────────────────────────────────────

export const useMyFirmsQuery = (enabled = true) =>
  useQuery({
    queryKey: myFirmsKey,
    queryFn: firmService.mine,
    enabled,
    retry: false,
    staleTime: 1000 * 60,
  });

export const useFirmManageQuery = (firmId?: string) =>
  useQuery({
    queryKey: firmKey(firmId ?? ''),
    queryFn: () => firmService.manage(firmId as string),
    enabled: Boolean(firmId),
    retry: false,
    staleTime: 1000 * 30,
  });

// ── Writes ──────────────────────────────────────────────────────────────────

/** Mutations returning the whole firm seed the cache with the fresh checklist. */
const useFirmWriter = <TArgs>(
  firmId: string | undefined,
  fn: (args: TArgs) => Promise<MyFirm>,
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
    onSuccess: (data) => {
      if (firmId) queryClient.setQueryData(firmKey(firmId), data);
      queryClient.invalidateQueries({ queryKey: myFirmsKey });
    },
  });
};

export const useUpdateFirmMutation = (firmId?: string) =>
  useFirmWriter<FirmPatch>(
    firmId,
    (payload) => firmService.patch(firmId as string, payload),
    'Those changes could not be saved.'
  );

/**
 * Offices, members and documents are separate resources, so the cached firm
 * (and its checklist) goes stale on every write — refetch rather than patching
 * it by hand.
 */
const useFirmSubResourceWriter = <TArgs>(
  firmId: string | undefined,
  fn: (args: TArgs) => Promise<unknown>,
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
    onSuccess: () => {
      if (firmId) {
        queryClient.invalidateQueries({ queryKey: firmKey(firmId) });
      }
    },
  });
};

export const useAddOfficeMutation = (firmId?: string) =>
  useFirmSubResourceWriter<FirmOfficePayload>(
    firmId,
    (payload) => firmService.addOffice(firmId as string, payload),
    'That office could not be added.'
  );

export const useRemoveOfficeMutation = (firmId?: string) =>
  useFirmSubResourceWriter<number>(
    firmId,
    (officeId) => firmService.removeOffice(firmId as string, officeId),
    'That office could not be removed.'
  );

/**
 * Adding a member fails with `400` when nobody holds that email — the person
 * must already have a Sheria Lab account. Say so plainly rather than
 * reporting a generic failure, because the fix is "ask them to register".
 */
export const useAddMemberMutation = (firmId?: string) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: {
      email: string;
      role: FirmMemberRole;
      title?: string;
    }) => {
      try {
        return await firmService.addMember(firmId as string, payload);
      } catch (error) {
        throw new Error(
          getApiErrorMessage(
            error,
            'That colleague could not be added to the firm.'
          )
        );
      }
    },
    onSuccess: () => {
      if (firmId) {
        queryClient.invalidateQueries({ queryKey: firmKey(firmId) });
      }
    },
  });
};

export const useRemoveMemberMutation = (firmId?: string) =>
  useFirmSubResourceWriter<number>(
    firmId,
    (memberId) => firmService.removeMember(firmId as string, memberId),
    'That colleague could not be removed.'
  );

// ── Roster additions ────────────────────────────────────────────────────────

/**
 * Asking for an advocate to be added.
 *
 * Nothing appears on the firm's page when this succeeds — the request goes to
 * an administrator who verifies the practising number, and approval is what
 * adds them. The firm's own query is still invalidated so the pending row
 * shows up immediately: the answer to "did that work?" is the request
 * appearing in the list, not the advocate appearing on the roster.
 */
export const useFirmRosterRequestsQuery = (firmId?: string) =>
  useQuery({
    queryKey: rosterRequestsKey(firmId ?? ''),
    queryFn: () => firmService.rosterRequests(firmId as string),
    enabled: Boolean(firmId),
    retry: false,
  });

export const useRequestRosterAdvocateMutation = (firmId?: string) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: FirmRosterRequestPayload) => {
      try {
        return await firmService.requestRosterAdvocate(
          firmId as string,
          payload
        );
      } catch (error) {
        throw new Error(
          getApiErrorMessage(error, 'That advocate could not be submitted.')
        );
      }
    },
    onSuccess: () => {
      if (firmId) {
        queryClient.invalidateQueries({ queryKey: rosterRequestsKey(firmId) });
      }
    },
  });
};

/** Narrow helper for the "is this my firm?" check on a public profile. */
export const isAxios404 = (error: unknown) =>
  axios.isAxiosError(error) && error.response?.status === 404;
