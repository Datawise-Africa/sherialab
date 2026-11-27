/**
 * Bucket chat sessions by recency.
 *
 * A flat list of titles does not read as history — you cannot tell yesterday's
 * thread from one three weeks old without comparing timestamps on every row.
 * Grouping puts that information in one label per bucket instead of a date on
 * every line, which is why the rows can then lose their per-row timestamps.
 *
 * Buckets are calendar-based, not elapsed-hours: something from 11pm last night
 * belongs under "Yesterday" at 9am, even though it is only ten hours old.
 */

export type SessionLike = {
  id: string;
  updatedAt: string | Date;
};

export type SessionGroup<T> = {
  label: string;
  sessions: T[];
};

const dayInMs = 24 * 60 * 60 * 1000;

function startOfDay(date: Date): number {
  return new Date(
    date.getFullYear(),
    date.getMonth(),
    date.getDate()
  ).getTime();
}

function bucketFor(updatedAt: string | Date, now: Date): string {
  const date = updatedAt instanceof Date ? updatedAt : new Date(updatedAt);
  if (Number.isNaN(date.getTime())) return 'Earlier';

  const days = Math.round((startOfDay(now) - startOfDay(date)) / dayInMs);

  // A clock skew or an optimistic local timestamp can land just ahead of now;
  // that is still "today" to the person reading it, not a bucket of its own.
  if (days <= 0) return 'Today';
  if (days === 1) return 'Yesterday';
  if (days < 7) return 'Previous 7 days';
  if (days < 30) return 'Previous 30 days';
  return 'Earlier';
}

const bucketOrder = [
  'Today',
  'Yesterday',
  'Previous 7 days',
  'Previous 30 days',
  'Earlier',
];

export function groupSessionsByRecency<T extends SessionLike>(
  sessions: readonly T[],
  now: Date = new Date()
): SessionGroup<T>[] {
  const buckets = new Map<string, T[]>();

  for (const session of sessions) {
    const label = bucketFor(session.updatedAt, now);
    const existing = buckets.get(label);
    if (existing) existing.push(session);
    else buckets.set(label, [session]);
  }

  return bucketOrder
    .filter((label) => buckets.has(label))
    .map((label) => ({ label, sessions: buckets.get(label) ?? [] }));
}
