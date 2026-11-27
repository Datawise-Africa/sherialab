/**
 * `/bff/*` — the browser's only door to Django.
 *
 * Every request arrives same-origin without an Authorization header; this
 * route reads the session cookie and attaches the token server-side. The
 * client calls `/bff/...` and never holds a token.
 *
 * Mounted at `/bff` rather than `/api` deliberately: Vite's dev server proxies
 * `/api` straight to Django (`vite.config.ts`), so a route there would be
 * bypassed in development and only work in production — the worst kind of
 * difference to debug.
 *
 * Forwards method, body and query, and passes Django's status and body
 * straight back. The token is refreshed here when it is close to expiring —
 * the browser cannot see the cookie, so it cannot notice a stale token or do
 * anything about it; only this hop can.
 */

import { ensureAccessToken } from '~/lib/auth/session.server';
import {
  apiOrigin,
  bffTargetPath,
  proxyIdentityHeaders,
} from '~/lib/auth/api.server';
import type { Route } from './+types/bff.$';

/**
 * Request headers that travel on to Django.
 *
 * `X-Anon-Id` is the free quota's per-device key, and `X-Search-Intent` tells
 * the search endpoint whether this call is a deliberate search or a filter
 * echo — dropped, every anonymous search was free forever. The visitor's IP is
 * *not* in this list: the browser never sends `X-Forwarded-For`, so there is
 * nothing to forward, and it is asserted by `proxyIdentityHeaders` instead.
 */
const FORWARDED_REQUEST_HEADERS = ['X-Anon-Id', 'X-Search-Intent'];

/**
 * Response headers that travel back to the browser.
 *
 * `X-Accel-Buffering: no` and `Cache-Control: no-cache` are what stop Nginx
 * buffering the chat stream — Django sets them on its `text/event-stream`
 * response, and dropping them here would hold every token back until the
 * answer was complete, which is the hang this project has already debugged
 * once. `Content-Disposition` names a downloaded attachment, and `Retry-After`
 * carries the wait on a 429.
 */
const FORWARDED_RESPONSE_HEADERS = [
  'Content-Type',
  'Cache-Control',
  'Content-Disposition',
  'X-Accel-Buffering',
  'Retry-After',
  'Server-Timing',
];

async function proxy({ request }: Route.LoaderArgs) {
  const { token, setCookie } = await ensureAccessToken(request);
  const url = new URL(request.url);
  const path = bffTargetPath(url.pathname);
  // Django serves `/auth/...` beside `/api/...`, not under it, so the prefix
  // travels in the path rather than being assumed here.
  const target = `${apiOrigin()}/${path}${url.search}`;

  const headers = new Headers();
  const contentType = request.headers.get('Content-Type');
  if (contentType) headers.set('Content-Type', contentType);
  if (token) headers.set('Authorization', `Bearer ${token}`);

  for (const name of FORWARDED_REQUEST_HEADERS) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  for (const [name, value] of Object.entries(proxyIdentityHeaders(request))) {
    headers.set(name, value);
  }

  // Gunicorn's WSGI environment does not provide a usable CONTENT_LENGTH
  // for an HTTP request forwarded with Transfer-Encoding: chunked. Django
  // therefore sees request.data as empty, even though the browser sent JSON.
  // Send ordinary API bodies as length-delimited bytes. This also preserves
  // multipart bytes and boundaries; do not decode the request as text.
  //
  // Large uploads can still stream *if* the incoming request has a known
  // length. Without one, use the compatible buffered path rather than send a
  // chunked request that Django silently treats as empty.
  const hasBody = !['GET', 'HEAD'].includes(request.method);
  const declaredLength = request.headers.get('Content-Length');
  const lengthIsKnown =
    declaredLength !== null && /^(0|[1-9]\d*)$/.test(declaredLength);
  const isUpload =
    contentType?.toLowerCase().startsWith('multipart/form-data') ||
    contentType?.toLowerCase().startsWith('application/octet-stream');
  const streamUpload = Boolean(
    hasBody && request.body && isUpload && lengthIsKnown
  );

  let body: BodyInit | undefined;
  if (hasBody) {
    if (streamUpload) {
      body = request.body!;
      headers.set('Content-Length', declaredLength!);
    } else {
      const bytes = await request.arrayBuffer();
      body = bytes;
      headers.set('Content-Length', String(bytes.byteLength));
    }
  }

  const upstream: RequestInit & { duplex?: 'half' } = {
    method: request.method,
    headers,
    body,
    ...(streamUpload ? { duplex: 'half' as const } : {}),
    signal: request.signal,
  };
  const response = await fetch(target, upstream);

  const responseHeaders = new Headers();
  for (const name of FORWARDED_RESPONSE_HEADERS) {
    const value = response.headers.get(name);
    if (value) responseHeaders.set(name, value);
  }
  // A refreshed (or destroyed) session only survives if its cookie rides back
  // out on this response — otherwise the next call refreshes all over again.
  if (setCookie) responseHeaders.set('Set-Cookie', setCookie);

  return new Response(response.body, {
    status: response.status,
    headers: responseHeaders,
  });
}

export const loader = proxy;
export const action = proxy as unknown as (
  args: Route.ActionArgs
) => Promise<Response>;
