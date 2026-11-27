import type {
  ChatLogsQueryParams,
  SystemLogsQueryParams,
} from '~/lib/schema/admin.schema';

export const adminKeys = {
  all: ['admin'] as const,
  // No argument gives the prefix every window shares — invalidating after a
  // feedback change has to reach all of them, not just the one on screen.
  stats: (days?: number) =>
    days === undefined
      ? ([...adminKeys.all, 'stats'] as const)
      : ([...adminKeys.all, 'stats', days] as const),
  usersOverview: () => [...adminKeys.all, 'users-overview'] as const,
  chatLogs: () => [...adminKeys.all, 'chat-logs'] as const,
  chatLogsList: (params: ChatLogsQueryParams) =>
    [...adminKeys.chatLogs(), 'list', params] as const,
  chatLogDetail: (id: string) =>
    [...adminKeys.chatLogs(), 'detail', id] as const,
  systemLogs: () => [...adminKeys.all, 'system-logs'] as const,
  systemLogsList: (params: SystemLogsQueryParams) =>
    [...adminKeys.systemLogs(), 'list', params] as const,
} as const;
