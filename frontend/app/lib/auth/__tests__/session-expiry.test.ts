import { describe, expect, it } from 'vitest';

import { isAccessTokenFresh, jwtExpiry } from '~/lib/auth/session.server';

/** A JWT with only the claims these helpers read. Never verified, only decoded. */
function tokenExpiringAt(secondsFromNow: number): string {
  const claims = { exp: Math.floor(Date.now() / 1000) + secondsFromNow };
  const payload = Buffer.from(JSON.stringify(claims)).toString('base64url');
  return `header.${payload}.signature`;
}

describe('jwtExpiry', () => {
  it('reads exp from the token rather than assuming a lifetime', () => {
    const expiry = jwtExpiry(tokenExpiringAt(3600));
    expect(expiry).toBeGreaterThan(Date.now());
    expect(expiry).toBeLessThan(Date.now() + 3_601_000);
  });

  it('treats an unreadable token as already expired', () => {
    // 0 means "refresh now" rather than "valid forever", which is the safe
    // direction: the worst case is one wasted refresh, not a rejected call.
    expect(jwtExpiry('not-a-jwt')).toBe(0);
    expect(jwtExpiry('')).toBe(0);
    expect(jwtExpiry('a.b.c')).toBe(0);
  });
});

describe('isAccessTokenFresh', () => {
  const session = (accessExpiresAt?: number) => ({
    get: (_key: 'accessExpiresAt') => accessExpiresAt,
  });

  it('is fresh with time to spare', () => {
    expect(isAccessTokenFresh(session(Date.now() + 3_600_000))).toBe(true);
  });

  it('is not fresh once expired', () => {
    expect(isAccessTokenFresh(session(Date.now() - 1000))).toBe(false);
  });

  it('is not fresh inside the skew window', () => {
    // A token with 30s left would expire between this check and Django reading
    // it, which the user experiences as a random logout.
    expect(isAccessTokenFresh(session(Date.now() + 30_000))).toBe(false);
  });

  it('is not fresh when nothing was stamped', () => {
    expect(isAccessTokenFresh(session(undefined))).toBe(false);
  });
});
