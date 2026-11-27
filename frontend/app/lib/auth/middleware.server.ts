/**
 * Route protection that happens before the page renders.
 *
 * This is the payoff of moving the session into a cookie. A client-side guard
 * can only react after the route has already rendered — which is why typing a
 * protected URL used to show the page, then a blank frame, then a bounce. On
 * the server the answer is known before the first byte, so an unauthorised
 * visitor gets a redirect and never sees the surface at all.
 *
 * The API remains the thing that actually enforces access; this decides what
 * gets rendered, and it does so without trusting anything the browser sent
 * beyond a signed cookie.
 */

import { createContext, redirect } from 'react-router';
import type { MiddlewareFunction } from 'react-router';

import { getSessionUser, type SessionUser } from '~/lib/auth/session.server';
import { appendReturnTo, sanitizeReturnTo } from '~/lib/utils/safe-return';

/** Set by `requireSession`, read by any loader below it. */
export const userContext = createContext<SessionUser | null>(null);

type MiddlewareArgs = Parameters<MiddlewareFunction>[0];

export async function requireSession({
  request,
  context,
}: MiddlewareArgs): Promise<void> {
  const user = await getSessionUser(request);

  if (!user) {
    const url = new URL(request.url);
    throw redirect(appendReturnTo('/login', `${url.pathname}${url.search}`));
  }

  context.set(userContext, user);
}

export async function requireProfessional({
  request,
  context,
}: MiddlewareArgs): Promise<void> {
  const user = await getSessionUser(request);

  if (!user) {
    const url = new URL(request.url);
    throw redirect(appendReturnTo('/login', `${url.pathname}${url.search}`));
  }

  // An administrator oversees the marketplace rather than practising in it, so
  // they are sent to the surface that is theirs instead of borrowing an
  // advocate's. The API says the same: `IsProfessional` refuses a superuser.
  if (user.is_superuser) throw redirect('/admin/dashboard');

  if (user.account_type === 'client') {
    throw redirect('/join-marketplace');
  }

  context.set(userContext, user);
}

/**
 * The client side of the marketplace: sending requests, and reviewing the
 * professional who answered.
 *
 * An account is one identity here. A verified advocate is an advocate on every
 * screen — they answer requests rather than send them — and a firm does not
 * brief other advocates through the directory that lists it. Both are sent to
 * their own dashboard rather than a sign-in form, because they are signed in;
 * they are simply not who this surface is for.
 */
export async function requireClient({
  request,
  context,
}: MiddlewareArgs): Promise<void> {
  const user = await getSessionUser(request);

  if (!user) {
    const url = new URL(request.url);
    throw redirect(appendReturnTo('/login', `${url.pathname}${url.search}`));
  }

  if (user.is_superuser) throw redirect('/admin/dashboard');
  if (user.account_type !== 'client') throw redirect('/dashboard');

  context.set(userContext, user);
}

export async function requireSuperuser({
  request,
  context,
}: MiddlewareArgs): Promise<void> {
  const user = await getSessionUser(request);

  if (!user) {
    const url = new URL(request.url);
    throw redirect(appendReturnTo('/login', `${url.pathname}${url.search}`));
  }

  // Not a redirect to `/login`: they *are* signed in, and sending them to a
  // sign-in form for a page their account will never reach reads as a bug.
  // Home is the honest destination.
  if (!user.is_superuser) throw redirect('/');

  context.set(userContext, user);
}

/**
 * The other direction: keep a signed-in visitor off the sign-in and sign-up
 * forms.
 *
 * `/register` used to render a blank Create Account form mid-session, with
 * nothing saying an account was already open (A6). Where they land follows the
 * same rule as the login redirect, so arriving at `/login` signed in is the
 * same as having just signed in.
 */
export async function redirectIfSignedIn({
  request,
}: MiddlewareArgs): Promise<void> {
  const user = await getSessionUser(request);
  if (!user) return;

  const url = new URL(request.url);
  const returnTo = sanitizeReturnTo(url.searchParams.get('returnTo'));
  if (returnTo) throw redirect(returnTo);

  if (user.is_superuser) throw redirect('/admin/dashboard');
  throw redirect(user.account_type === 'client' ? '/' : '/dashboard');
}

/**
 * Keep an administrator out of the marketplace's consumer entrance.
 *
 * An administrator oversees the marketplace: they moderate profiles, work the
 * application queue and read reported reviews. Browsing the directory to hire
 * someone is not part of that, and the API refuses every action it would lead
 * to — so the honest answer is their own surface, not a directory with every
 * button disabled.
 *
 * Anonymous and client visitors pass untouched: this is a public page, and it
 * is the one the whole marketplace is entered through.
 */
export async function refuseAdminBrowsing({
  request,
}: MiddlewareArgs): Promise<void> {
  const user = await getSessionUser(request);
  if (user?.is_superuser) throw redirect('/admin/dashboard');
}
