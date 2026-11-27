/**
 * Marketplace moderation (spec §88–§92). Superuser only.
 *
 * This is the surface that actually publishes a profile — nothing a
 * professional does approves their own listing, so without these screens a
 * submitted advocate waits forever or someone reaches for Django admin.
 *
 * The queue defaults to `submitted` + `under_review`, **oldest first**:
 * newest-first would let the earliest applicants starve.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';
import { getApiErrorMessage } from '~/lib/api/errors';
import type {
  AdminReview,
  MarketplaceAdminStats,
  ModerationAction,
  ModerationDetail,
  ModerationQueueRow,
  Paginated,
  ProfileStatus,
  ReviewModerationAction,
  ReviewModerationPayload,
  RosterRequestQueueEntry,
} from '~/lib/types/marketplace';

import { marketplaceKeys } from './query-keys';

export type ModerationKind = 'lawyers' | 'firms';

const moderationKeys = {
  root: () => [...marketplaceKeys.all, 'moderation'] as const,
  stats: () => [...marketplaceKeys.all, 'moderation', 'stats'] as const,
  queue: (kind: ModerationKind, statuses: string[], search: string) =>
    [...marketplaceKeys.all, 'moderation', kind, statuses, search] as const,
  detail: (kind: ModerationKind, id: string) =>
    [...marketplaceKeys.all, 'moderation', kind, 'detail', id] as const,
};

/**
 * Which decisions make sense from where the profile currently is. Offering
 * "approve" on an already-approved profile, or "suspend" on a draft, invites
 * a 400 the administrator cannot act on.
 */
export const availableActions = (status: ProfileStatus): ModerationAction[] => {
  switch (status) {
    case 'submitted':
    case 'under_review':
      return ['approved', 'rejected', 'info_requested'];
    case 'approved':
      return ['suspended'];
    case 'suspended':
      return ['reactivated'];
    case 'rejected':
      return ['approved', 'info_requested'];
    default:
      return [];
  }
};

export const ACTION_LABELS: Record<
  ModerationAction,
  { label: string; description: string; requiresNotes: boolean }
> = {
  approved: {
    label: 'Approve',
    description: 'Publishes the profile to the marketplace.',
    requiresNotes: false,
  },
  rejected: {
    label: 'Reject',
    description: 'Refuses the application. They can edit and resubmit.',
    requiresNotes: true,
  },
  info_requested: {
    label: 'Request more information',
    description: 'Reopens the profile for editing without rejecting it.',
    requiresNotes: true,
  },
  suspended: {
    label: 'Suspend',
    description: 'Removes a live profile from the marketplace.',
    requiresNotes: false,
  },
  reactivated: {
    label: 'Reactivate',
    description: 'Restores a suspended profile to approved.',
    requiresNotes: false,
  },
};

export const moderationService = {
  stats: async () => {
    const { data } = await apiClient.get<MarketplaceAdminStats>(
      '/marketplace/admin/stats/'
    );
    return data;
  },

  queue: async (kind: ModerationKind, statuses: string[], search: string) => {
    const params = new URLSearchParams();
    // `status` is repeatable — the queue reads them as OR.
    for (const status of statuses) params.append('status', status);
    if (search) params.set('search', search);
    const { data } = await apiClient.get<Paginated<ModerationQueueRow>>(
      `/marketplace/admin/${kind}/?${params}`
    );
    return data;
  },

  detail: async (kind: ModerationKind, id: string) => {
    const { data } = await apiClient.get<ModerationDetail>(
      `/marketplace/admin/${kind}/${id}/`
    );
    return data;
  },

  decide: async (
    kind: ModerationKind,
    id: string,
    action: ModerationAction,
    notes: string
  ) => {
    const { data } = await apiClient.post<ModerationDetail>(
      `/marketplace/admin/${kind}/${id}/`,
      { action, notes }
    );
    return data;
  },
};

export const useModerationStatsQuery = () =>
  useQuery({
    queryKey: moderationKeys.stats(),
    queryFn: moderationService.stats,
    staleTime: 1000 * 30,
  });

export const useModerationQueueQuery = (
  kind: ModerationKind,
  statuses: string[],
  search: string
) =>
  useQuery({
    queryKey: moderationKeys.queue(kind, statuses, search),
    queryFn: () => moderationService.queue(kind, statuses, search),
    staleTime: 1000 * 15,
    placeholderData: (previous) => previous,
  });

export const useModerationDetailQuery = (kind: ModerationKind, id?: string) =>
  useQuery({
    queryKey: moderationKeys.detail(kind, id ?? ''),
    queryFn: () => moderationService.detail(kind, id as string),
    enabled: Boolean(id),
    staleTime: 1000 * 15,
  });

export const useModerationDecisionMutation = (
  kind: ModerationKind,
  id?: string
) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      action,
      notes,
    }: {
      action: ModerationAction;
      notes: string;
    }) => {
      try {
        return await moderationService.decide(
          kind,
          id as string,
          action,
          notes
        );
      } catch (error) {
        throw new Error(
          getApiErrorMessage(error, 'That decision could not be recorded.')
        );
      }
    },
    onSuccess: (data) => {
      if (id) queryClient.setQueryData(moderationKeys.detail(kind, id), data);
      // The decision moves the profile between queues and shifts the counters,
      // so both have to go — not just the row that changed.
      queryClient.invalidateQueries({ queryKey: moderationKeys.root() });
    },
  });
};

// ── Reported reviews (spec §91) ─────────────────────────────────────────────

/**
 * The review queue is a separate surface from profile moderation: it decides
 * whether a *published claim about a named professional* stands, which is the
 * highest-liability call in the product. The API defaults to reported reviews
 * because that is the set that needs a human.
 */
const reviewQueueKeys = {
  root: () => [...marketplaceKeys.all, 'review-moderation'] as const,
  queue: (statuses: string[], page: number) =>
    [...marketplaceKeys.all, 'review-moderation', statuses, page] as const,
  detail: (id: string) =>
    [...marketplaceKeys.all, 'review-moderation', 'detail', id] as const,
};

export const reviewModerationLabels: Record<
  ReviewModerationAction,
  { label: string; description: string }
> = {
  publish: {
    label: 'Keep published',
    description: 'The review stands and any open reports are resolved.',
  },
  hide: {
    label: 'Hide',
    description: 'Removes it from the public profile. Reversible.',
  },
  remove: {
    label: 'Remove',
    description: 'Takes it down for good. Use for abuse or a fabricated claim.',
  },
};

export const reviewModerationService = {
  queue: async (statuses: string[], page: number) => {
    const params = new URLSearchParams();
    for (const status of statuses) params.append('status', status);
    if (page > 1) params.set('page', String(page));
    const { data } = await apiClient.get<Paginated<AdminReview>>(
      `/marketplace/admin/reviews/?${params}`
    );
    return data;
  },

  detail: async (id: string) => {
    const { data } = await apiClient.get<AdminReview>(
      `/marketplace/admin/reviews/${id}/`
    );
    return data;
  },

  decide: async (id: string, payload: ReviewModerationPayload) => {
    const { data } = await apiClient.post<AdminReview>(
      `/marketplace/admin/reviews/${id}/`,
      payload
    );
    return data;
  },
};

export const useReviewQueueQuery = (statuses: string[], page = 1) =>
  useQuery({
    queryKey: reviewQueueKeys.queue(statuses, page),
    queryFn: () => reviewModerationService.queue(statuses, page),
    staleTime: 1000 * 15,
    placeholderData: (previous) => previous,
  });

export const useReviewModerationDetailQuery = (id?: string) =>
  useQuery({
    queryKey: reviewQueueKeys.detail(id ?? ''),
    queryFn: () => reviewModerationService.detail(id as string),
    enabled: Boolean(id),
    staleTime: 1000 * 15,
  });

export const useReviewModerationMutation = (id?: string) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: ReviewModerationPayload) => {
      try {
        return await reviewModerationService.decide(id as string, payload);
      } catch (error) {
        throw new Error(
          getApiErrorMessage(error, 'That decision could not be recorded.')
        );
      }
    },
    onSuccess: (data) => {
      if (id) queryClient.setQueryData(reviewQueueKeys.detail(id), data);
      // A decision moves the review out of the reported queue, so every page
      // of it is stale, not just the row.
      queryClient.invalidateQueries({ queryKey: reviewQueueKeys.root() });
    },
  });
};

// ── Roster additions ────────────────────────────────────────────────────────
//
// Firms asking to add an advocate after they are already live. A separate
// queue from join applications because the decision is narrower — one
// practising number to check, no account to create — and mixing it into the
// join queue would bury it behind applications that take ten times as long.

const rosterRequestKeys = {
  root: () => [...marketplaceKeys.all, 'roster-requests'] as const,
  queue: (statuses: string[]) =>
    [...marketplaceKeys.all, 'roster-requests', statuses] as const,
};

export const rosterRequestService = {
  queue: async (statuses: string[] = []) => {
    const params = new URLSearchParams();
    for (const status of statuses) params.append('status', status);

    const { data } = await apiClient.get<
      Paginated<RosterRequestQueueEntry> | RosterRequestQueueEntry[]
    >('/marketplace/admin/roster-requests/', { params });
    return Array.isArray(data) ? data : data.results;
  },

  decide: async (
    id: number,
    payload: { action: 'approve' | 'reject'; notes?: string }
  ) => {
    const { data } = await apiClient.post<RosterRequestQueueEntry>(
      `/marketplace/admin/roster-requests/${id}/`,
      payload
    );
    return data;
  },
};

export const useRosterRequestQueueQuery = (statuses: string[] = []) =>
  useQuery({
    queryKey: rosterRequestKeys.queue(statuses),
    queryFn: () => rosterRequestService.queue(statuses),
    staleTime: 1000 * 15,
  });

/**
 * Approve or reject one addition.
 *
 * Approving puts the advocate on the firm's roster, which is also where that
 * firm's practice areas come from — so the firm's public listing and the
 * directories are stale afterwards, not just this queue.
 */
export const useRosterRequestDecisionMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      id,
      ...payload
    }: {
      id: number;
      action: 'approve' | 'reject';
      notes?: string;
    }) => {
      try {
        return await rosterRequestService.decide(id, payload);
      } catch (error) {
        throw new Error(
          getApiErrorMessage(error, 'That decision could not be recorded.')
        );
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: rosterRequestKeys.root() });
      queryClient.invalidateQueries({ queryKey: marketplaceKeys.discovery() });
    },
  });
};
