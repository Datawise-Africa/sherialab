import { describe, expect, it } from 'vitest';

import { groupSessionsByRecency } from '~/lib/utils/group-sessions';

const now = new Date('2026-08-27T09:00:00');

function session(id: string, updatedAt: string) {
  return { id, updatedAt };
}

describe('groupSessionsByRecency', () => {
  it('buckets by calendar day, not elapsed hours', () => {
    // Ten hours old, but it belongs to yesterday as a person reads the list.
    const groups = groupSessionsByRecency(
      [
        session('a', '2026-08-27T08:00:00'),
        session('b', '2026-08-26T23:00:00'),
      ],
      now
    );

    expect(groups.map((g) => g.label)).toEqual(['Today', 'Yesterday']);
    expect(groups[0].sessions.map((s) => s.id)).toEqual(['a']);
    expect(groups[1].sessions.map((s) => s.id)).toEqual(['b']);
  });

  it('orders buckets newest first and omits empty ones', () => {
    const groups = groupSessionsByRecency(
      [
        session('old', '2026-01-04T09:00:00'),
        session('today', '2026-08-27T01:00:00'),
        session('week', '2026-08-23T09:00:00'),
      ],
      now
    );

    expect(groups.map((g) => g.label)).toEqual([
      'Today',
      'Previous 7 days',
      'Earlier',
    ]);
  });

  it('keeps a future timestamp in Today rather than inventing a bucket', () => {
    const groups = groupSessionsByRecency(
      [session('skewed', '2026-08-27T23:59:00')],
      now
    );

    expect(groups).toEqual([
      {
        label: 'Today',
        sessions: [{ id: 'skewed', updatedAt: '2026-08-27T23:59:00' }],
      },
    ]);
  });

  it('drops an unparseable date into Earlier instead of throwing', () => {
    const groups = groupSessionsByRecency([session('bad', 'not-a-date')], now);

    expect(groups.map((g) => g.label)).toEqual(['Earlier']);
  });
});
