import { useQuery } from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';
import type {
  ChatLogDetail,
  ChatLogListResponse,
  ChatLogsQueryParams,
  DashboardStats,
  SystemLogsQueryParams,
  SystemLogsResponse,
  UsersOverview,
} from '~/lib/schema/admin.schema';
import { adminKeys } from './query-keys';

export const useDashboardStatsQuery = (days = 7, enabled = true) =>
  useQuery({
    queryKey: adminKeys.stats(days),
    queryFn: async () => {
      const response = await apiClient.get<DashboardStats>(
        `/admin/dashboard/stats/?days=${days}`
      );
      return response.data;
    },
    enabled,
    staleTime: 1000 * 60,
  });

export const useUsersOverviewQuery = (enabled = true) =>
  useQuery({
    queryKey: adminKeys.usersOverview(),
    queryFn: async () => {
      const response = await apiClient.get<UsersOverview>(
        '/admin/users/overview/'
      );
      return response.data;
    },
    enabled,
    staleTime: 1000 * 60 * 5,
  });

const buildChatLogsSearchParams = (params: ChatLogsQueryParams) => {
  const search = new URLSearchParams();
  if (params.q) search.set('q', params.q);
  if (params.date_from) search.set('date_from', params.date_from);
  if (params.date_to) search.set('date_to', params.date_to);
  if (params.feedback && params.feedback !== 'any')
    search.set('feedback', params.feedback);
  if (params.ordering && params.ordering !== 'newest')
    search.set('ordering', params.ordering);
  if (params.session_id) search.set('session_id', params.session_id);
  if (params.page) search.set('page', String(params.page));
  if (params.page_size) search.set('page_size', String(params.page_size));
  return search;
};

export const useChatLogsQuery = (params: ChatLogsQueryParams, enabled = true) =>
  useQuery({
    queryKey: adminKeys.chatLogsList(params),
    queryFn: async () => {
      const search = buildChatLogsSearchParams(params);
      const qs = search.toString();
      const response = await apiClient.get<ChatLogListResponse>(
        `/admin/chat-logs/${qs ? `?${qs}` : ''}`
      );
      return response.data;
    },
    enabled,
    staleTime: 1000 * 30,
    placeholderData: (prev) => prev,
  });

export const useChatLogDetailQuery = (id: string | null | undefined) =>
  useQuery({
    queryKey: adminKeys.chatLogDetail(id ?? ''),
    queryFn: async () => {
      if (!id) throw new Error('No chat log id');
      const response = await apiClient.get<ChatLogDetail>(
        `/admin/chat-logs/${id}/`
      );
      return response.data;
    },
    enabled: Boolean(id),
    staleTime: 1000 * 60,
  });

export const useSystemLogsQuery = (
  params: SystemLogsQueryParams,
  enabled = true
) =>
  useQuery({
    queryKey: adminKeys.systemLogsList(params),
    queryFn: async () => {
      const search = new URLSearchParams();
      if (params.source) search.set('source', params.source);
      // Repeated rather than comma-joined: the API reads `getlist`, and a
      // comma would arrive as one level named "ERROR,WARNING".
      for (const level of params.levels ?? []) search.append('level', level);
      if (params.q) search.set('q', params.q);
      if (params.page) search.set('page', String(params.page));
      if (params.page_size) search.set('page_size', String(params.page_size));

      const qs = search.toString();
      const response = await apiClient.get<SystemLogsResponse>(
        `/admin/system-logs/${qs ? `?${qs}` : ''}`
      );
      return response.data;
    },
    enabled,
    // A log is only ever a snapshot; this one is refetched by asking, not on a
    // timer, so a reader scrolling a page is not moved out from under.
    staleTime: 1000 * 10,
    placeholderData: (prev) => prev,
  });
