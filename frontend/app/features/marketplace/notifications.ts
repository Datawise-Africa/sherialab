/**
 * Notification feed (spec §52).
 *
 * Polled, like everything else in this app — there is no broker behind the
 * API. The badge refetches on an interval and on window focus, which is the
 * closest thing to "you have mail" available without one.
 *
 * The interval is deliberately slow. This is a courtesy channel: the feed
 * exists so a state change is discoverable, not so it arrives within seconds,
 * and a tight poll across every authenticated page would cost far more than it
 * returns.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';
import { getApiErrorMessage } from '~/lib/api/errors';
import type { NotificationListResponse } from '~/lib/types/marketplace';

import { marketplaceKeys } from './query-keys';

export const NOTIFICATION_POLL_INTERVAL = 60_000;

const notificationKeys = {
  root: () => [...marketplaceKeys.all, 'notifications'] as const,
  list: (unreadOnly: boolean) =>
    [...marketplaceKeys.all, 'notifications', unreadOnly] as const,
};

export const notificationService = {
  list: async (unreadOnly = false) => {
    const params = new URLSearchParams();
    if (unreadOnly) params.set('unread', 'true');
    const { data } = await apiClient.get<NotificationListResponse>(
      `/marketplace/notifications/?${params}`
    );
    return data;
  },

  markRead: async (id?: string) => {
    const path = id
      ? `/marketplace/notifications/${id}/read/`
      : '/marketplace/notifications/read/';
    const { data } = await apiClient.post<{ unread_count: number }>(path, {});
    return data;
  },
};

export const useNotificationsQuery = (unreadOnly = false, enabled = true) =>
  useQuery({
    queryKey: notificationKeys.list(unreadOnly),
    queryFn: () => notificationService.list(unreadOnly),
    enabled,
    retry: false,
    staleTime: 1000 * 30,
    refetchInterval: enabled ? NOTIFICATION_POLL_INTERVAL : false,
    // Coming back to the tab is the strongest signal that someone wants to
    // know what they missed.
    refetchOnWindowFocus: true,
  });

export const useMarkNotificationReadMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (id?: string) => {
      try {
        return await notificationService.markRead(id);
      } catch (error) {
        throw new Error(
          getApiErrorMessage(error, 'That could not be marked as read.')
        );
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: notificationKeys.root() });
    },
  });
};
