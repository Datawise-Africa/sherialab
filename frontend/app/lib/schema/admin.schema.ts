import { z } from 'zod';

export const feedbackEnumSchema = z.enum(['any', 'liked', 'disliked', 'none']);
export type FeedbackFilter = z.infer<typeof feedbackEnumSchema>;

const feedbackRowSchema = z.object({
  id: z.string(),
  liked: z.boolean(),
  created_at: z.string(),
});

export type FeedbackRow = z.infer<typeof feedbackRowSchema>;

const queriesPerDayPointSchema = z.object({
  date: z.string(),
  count: z.number(),
});

const feedbackTrendPointSchema = z.object({
  date: z.string(),
  likes: z.number(),
  dislikes: z.number(),
});

export const dashboardStatsSchema = z.object({
  total_queries: z.number(),
  total_feedback: z.number(),
  total_likes: z.number(),
  total_dislikes: z.number(),
  feedback_ratio: z.number().nullable(),
  queries_per_day: z.array(queriesPerDayPointSchema),
  feedback_trends: z.array(feedbackTrendPointSchema),
  days: z.number(),
  start_date: z.string(),
  end_date: z.string(),
});

export type DashboardStats = z.infer<typeof dashboardStatsSchema>;

export const usersOverviewSchema = z.object({
  total_users: z.number(),
  active_users: z.number(),
  verified_users: z.number(),
  superusers: z.number(),
});

export type UsersOverview = z.infer<typeof usersOverviewSchema>;

export const chatLogListItemSchema = z.object({
  id: z.string(),
  session_id: z.string().nullable(),
  query_preview: z.string(),
  response_preview: z.string(),
  feedback: feedbackRowSchema.nullable(),
  created_at: z.string(),
});

export type ChatLogListItem = z.infer<typeof chatLogListItemSchema>;

export const chatLogListResponseSchema = z.object({
  count: z.number(),
  next: z.string().nullable(),
  previous: z.string().nullable(),
  results: z.array(chatLogListItemSchema),
});

export type ChatLogListResponse = z.infer<typeof chatLogListResponseSchema>;

export const chatLogDetailSchema = z.object({
  id: z.string(),
  session_id: z.string().nullable(),
  query: z.string(),
  response: z.string(),
  feedback: feedbackRowSchema.nullable(),
  created_at: z.string(),
});

export type ChatLogDetail = z.infer<typeof chatLogDetailSchema>;

export const feedbackResponseSchema = z.object({
  id: z.string(),
  liked: z.boolean(),
  created_at: z.string(),
});

export type FeedbackResponse = z.infer<typeof feedbackResponseSchema>;

/** Mirrors the API whitelist — anything else falls back to newest. */
export const chatLogOrderingSchema = z.enum([
  'newest',
  'oldest',
  'liked',
  'disliked',
]);

export type ChatLogOrdering = z.infer<typeof chatLogOrderingSchema>;

export interface ChatLogsQueryParams {
  q?: string;
  ordering?: ChatLogOrdering;
  date_from?: string;
  date_to?: string;
  feedback?: FeedbackFilter;
  session_id?: string;
  page?: number;
  page_size?: number;
}

/**
 * One line of the server's own log, already classified.
 *
 * `severity` is the server's call, not the page's: the API owns which levels
 * are alarming, so the viewer paints what it is told rather than keeping a
 * second copy of that judgement.
 */
export type SystemLogSeverity = 'error' | 'warning' | 'ok';

export type SystemLogEntry = {
  timestamp: string;
  level: string;
  severity: SystemLogSeverity;
  logger: string;
  origin: string;
  message: string;
};

export type SystemLogSource = 'audit' | 'debug';

export type SystemLogsQueryParams = {
  source?: SystemLogSource;
  levels?: string[];
  q?: string;
  page?: number;
  page_size?: number;
};

export type SystemLogsResponse = {
  source: SystemLogSource;
  sources: SystemLogSource[];
  count: number;
  page: number;
  page_size: number;
  /** The file was longer than the window read, so this is its most recent part. */
  truncated: boolean;
  severity_counts: Record<SystemLogSeverity, number>;
  results: SystemLogEntry[];
};
