/**
 * `POST /session` — start a session.  `DELETE /session` — end it.
 *
 * The browser posts credentials here rather than to Django. This route calls
 * Django, keeps the tokens in an httpOnly cookie, and returns only the user.
 * The password crosses one same-origin hop and the tokens never enter
 * JavaScript at all — which is the point: a token in localStorage is readable
 * by any script that manages to run on the page.
 *
 * Four things start a session, not one: signing in, verifying a new email,
 * resetting a password and activating an approved application. Django hands
 * back the same payload for all four (`authentication/sessions.py`), so they
 * are one route with an `intent` rather than four ways to mint a cookie.
 */

import { data } from 'react-router';

import { djangoFetch } from '~/lib/auth/api.server';
import {
  accessTokenExpiry,
  commitSession,
  destroySession,
  readSession,
} from '~/lib/auth/session.server';
import type { Route } from './+types/session';

export async function action({ request }: Route.ActionArgs) {
  const session = await readSession(request);

  if (request.method === 'DELETE') {
    return data(
      { ok: true },
      { headers: { 'Set-Cookie': await destroySession(session) } }
    );
  }

  if (request.method !== 'POST') {
    return data({ detail: 'Method not allowed.' }, { status: 405 });
  }

  const payload = (await request.json()) as {
    intent?: 'login' | 'verify' | 'reset' | 'activate';
    [key: string]: unknown;
  };
  const { intent = 'login', ...credentials } = payload;

  const endpoint = {
    login: '/auth/login/',
    verify: '/auth/verify-email/',
    reset: '/auth/reset-password/',
    activate: '/api/marketplace/applications/activate/',
  }[intent];

  if (!endpoint) {
    return data({ detail: 'Unknown session intent.' }, { status: 400 });
  }

  const response = await djangoFetch(endpoint, {
    method: 'POST',
    body: JSON.stringify(credentials),
  });

  const body = await response.json().catch(() => ({}));

  if (!response.ok) {
    // Django's message is the useful one ("Invalid email or password."), so it
    // is passed through rather than replaced with a generic failure.
    return data(body, { status: response.status });
  }

  // Verifying an already-verified account succeeds without issuing a session
  // — there is nothing to sign in with, and the caller handles that case.
  if (!body.access) return data(body, { status: response.status });

  session.set('access', body.access);
  session.set('refresh', body.refresh);
  session.set('user', body.user);
  // Stamped at issue so the server can tell a live token from a stale one
  // without asking Django first.
  session.set('accessExpiresAt', accessTokenExpiry(body.access));

  return data(
    { ...body, access: undefined, refresh: undefined, user: body.user },
    { headers: { 'Set-Cookie': await commitSession(session) } }
  );
}
