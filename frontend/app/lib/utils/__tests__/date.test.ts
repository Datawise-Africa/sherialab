import { describe, expect, it } from 'vitest';

import {
  formatDate,
  formatDateTime,
  formatRelative,
  parseISODate,
  toISODate,
} from '~/lib/utils/date';

describe('parseISODate / toISODate', () => {
  it('round-trips without drifting a day', () => {
    expect(toISODate(parseISODate('2026-03-04')!)).toBe('2026-03-04');
  });

  it('reads the ISO day as a local day, not UTC midnight', () => {
    // `new Date('2026-03-04')` is UTC midnight, which is 3 March anywhere west
    // of Greenwich. The calendar must show the day the API sent.
    expect(parseISODate('2026-03-04')?.getDate()).toBe(4);
  });

  it('returns undefined for empty and malformed values', () => {
    expect(parseISODate('')).toBeUndefined();
    expect(parseISODate(null)).toBeUndefined();
    expect(parseISODate('not-a-date')).toBeUndefined();
  });

  it('spells the month out so 03/04 cannot be misread', () => {
    expect(formatDate('2026-03-04T00:00:00')).toBe('4 Mar 2026');
  });

  it('renders nothing for an unparseable date', () => {
    expect(formatDate('nope')).toBe('');
  });
});

describe('formatDateTime', () => {
  it('is formatDate plus the clock, so the two read as one product', () => {
    const value = '2026-03-04T14:05:00';
    expect(formatDateTime(value)).toContain(formatDate(value));
    expect(formatDateTime(value)).toMatch(/\d{2}:\d{2}/);
  });

  it('renders a dash for null and for an unparseable value', () => {
    // Admin tables have rows with no timestamp yet; a dash is a value, an
    // "Invalid Date" is a bug on screen.
    expect(formatDateTime(null)).toBe('—');
    expect(formatDateTime('nope')).toBe('—');
  });
});

describe('formatRelative', () => {
  const minutesAgo = (n: number) => new Date(Date.now() - n * 60_000);

  it('counts up through the units', () => {
    expect(formatRelative(minutesAgo(0))).toBe('just now');
    expect(formatRelative(minutesAgo(5))).toBe('5m ago');
    expect(formatRelative(minutesAgo(180))).toBe('3h ago');
    expect(formatRelative(minutesAgo(60 * 24 * 2))).toBe('2d ago');
  });

  it('falls back to a calendar date past a week', () => {
    // Same formatter as every other date on screen — that was the point.
    const old = new Date(2026, 0, 15);
    expect(formatRelative(old)).toBe(formatDate(old));
  });

  it('returns nothing for null or an unparseable value', () => {
    expect(formatRelative(null)).toBe('');
    expect(formatRelative('not a date')).toBe('');
  });
});
