/**
 * The session, as an httpOnly cookie the browser cannot read.
 *
 * Today the access and refresh tokens live in a redux-persist slice in
 * localStorage, which means any script on the page can read them — one XSS is
 * one stolen session — and the server cannot see them at all, which is why
 * route protection has to happen after render and why the shell flashes
 * signed-out on first paint.
 *
 * Here the tokens go in a signed, httpOnly cookie instead. JavaScript cannot
 * touch it, and the server gets the session on every request, which is what
 * lets middleware refuse a protected route before a single byte of that page
 * is rendered.
 *
 * The browser never talks to Django directly under this model: it calls
 * same-origin routes, the server attaches the token. See `routes/api.$.ts`.
 */

import { createCookieSessionStorage } from 'react-router';

import { djangoFetch } from './api.server';

export type SessionUser = {
  id: string;
  email: string;
  /** Mirrors `RawUser`, since the client reads this straight off the loader. */
  account_type: 'client' | 'lawyer' | 'firm_admin' | null;
  is_verified: boolean;
  is_active: boolean;
  is_superuser: boolean;
};

export type SessionData = {
  access: string;
  refresh: string;
  user: SessionUser;
  /**
   * When the access token stops being accepted, in epoch ms.
   *
   * Read from the JWT's own `exp` rather than assumed from a lifetime constant
   * — the server that issued it is the authority, and a constant here would
   * quietly drift the day someone changes `ACCESS_TOKEN_LIFETIME` in Django.
   */
  accessExpiresAt: number;
};

// A dev fallback keeps `pnpm dev` working out of the box; production refuses
// to start on a default secret rather than signing cookies with a known key.
function sessionSecret(): string {
  const secret = process.env.SESSION_SECRET;
  if (secret) return secret;
  if (process.env.NODE_ENV === 'production') {
    throw new Error('SESSION_SECRET must be set in production.');
  }
  return 'dev-only-insecure-session-secret';
}

const storage = createCookieSessionStorage<SessionData>({
  cookie: {
    name: '__sheria_session',
    httpOnly: true,
    sameSite: 'lax',
    path: '/',
    secrets: [sessionSecret()],
    secure: process.env.NODE_ENV === 'production',
    maxAge: 60 * 60 * 24 * 7,
  },
});

export const { getSession, commitSession, destroySession } = storage;

/**
 * The `exp` claim, in epoch ms.
 *
 * Decoded, not verified: this token arrived inside our own signed cookie, or
 * straight from the login response we just made. Verifying the signature here
 * would need Django's secret, which the web server has no business holding —
 * and a forged `exp` gains nothing, since Django checks the real one and
 * refuses the call.
 */
export function jwtExpiry(token: string): number {
  try {
    const [, payload] = token.split('.');
    const claims = JSON.parse(
      Buffer.from(payload, 'base64url').toString('utf8')
    ) as { exp?: number };
    return claims.exp ? claims.exp * 1000 : 0;
  } catch {
    // An unreadable token is treated as already expired, so the next call
    // refreshes instead of sending something Django will reject.
    return 0;
  }
}

/**
 * A token is "fresh" only if it has more than this left to run.
 *
 * A token that expires between our check and Django reading it is a 401 the
 * user sees as a random logout, so anything inside the window is refreshed
 * ahead of time.
 */
const REFRESH_SKEW_MS = 60_000;

/** Kept as a name for the access token specifically; same decode. */
export const accessTokenExpiry = jwtExpiry;

export function isAccessTokenFresh(session: {
  get: (key: 'accessExpiresAt') => number | undefined;
}): boolean {
  const expiresAt = session.get('accessExpiresAt');
  if (!expiresAt) return false;
  return expiresAt - Date.now() > REFRESH_SKEW_MS;
}

export async function readSession(request: Request) {
  return getSession(request.headers.get('Cookie'));
}

/**
 * The signed-in user, or `null` once the session can no longer be renewed.
 *
 * A cookie outliving its refresh token would otherwise render the whole
 * signed-in shell around an account that cannot make a single API call — the
 * user sees their dashboard, and every panel in it fails.
 */
export async function getSessionUser(
  request: Request
): Promise<SessionUser | null> {
  const session = await readSession(request);
  const user = session.get('user');
  if (!user) return null;

  const refresh = session.get('refresh');
  if (!refresh) return null;

  const refreshExpiry = jwtExpiry(refresh);
  if (!refreshExpiry || refreshExpiry <= Date.now()) return null;

  return user;
}

export async function getAccessToken(request: Request): Promise<string | null> {
  const session = await readSession(request);
  return session.get('access') ?? null;
}

/**
 * The access token to send to Django, refreshed first if it is about to die.
 *
 * Returns the token plus a `Set-Cookie` when the session changed — the caller
 * has to put that on its own response, or the refreshed token is thrown away
 * and every subsequent request refreshes again.
 *
 * `null` means the session is gone: the refresh token was rejected too, and
 * the caller should treat the request as signed out.
 */
export async function ensureAccessToken(request: Request): Promise<{
  token: string | null;
  setCookie?: string;
}> {
  const session = await readSession(request);
  const access = session.get('access');
  if (!access) return { token: null };

  if (isAccessTokenFresh(session)) return { token: access };

  const refresh = session.get('refresh');
  if (!refresh) return { token: null };

  const response = await djangoFetch('/auth/refresh-token/', {
    method: 'POST',
    body: JSON.stringify({ refresh }),
  });

  if (!response.ok) {
    // Refresh expired or blacklisted: the session is over, and saying so is
    // better than looping on a token Django will keep refusing.
    return { token: null, setCookie: await destroySession(session) };
  }

  const data = (await response.json()) as { access: string; refresh?: string };
  session.set('access', data.access);
  session.set('accessExpiresAt', accessTokenExpiry(data.access));
  // `ROTATE_REFRESH_TOKENS` is off today, but honouring a rotated one costs a
  // line and stops this breaking silently if that setting is ever turned on.
  if (data.refresh) session.set('refresh', data.refresh);

  return { token: data.access, setCookie: await commitSession(session) };
}
