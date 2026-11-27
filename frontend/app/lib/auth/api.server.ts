/**
 * Server-side calls to Django.
 *
 * The base URL is read from `process.env` rather than `import.meta.env` on
 * purpose: it is a server concern now, and reading it at request time means
 * the same build can point at a different API per environment.
 */

export function apiOrigin(): string {
  const raw =
    process.env.API_ORIGIN ??
    process.env.VITE_API_BASE_URL ??
    'http://localhost:8000/api';
  // `VITE_API_BASE_URL` carries the `/api` suffix; the origin is what we want,
  // since `/auth/...` sits beside `/api/...` rather than under it.
  return raw.replace(/\/api\/?$/, '');
}

export async function djangoFetch(
  path: string,
  init: RequestInit = {},
  token?: string | null
): Promise<Response> {
  const headers = new Headers(init.headers);
  if (!headers.has('Content-Type') && init.body) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) headers.set('Authorization', `Bearer ${token}`);

  return fetch(`${apiOrigin()}${path}`, { ...init, headers });
}

/**
 * The Django path behind a `/bff/...` URL.
 *
 * Taken from the pathname rather than the route's splat param, which drops the
 * trailing slash — and Django's `APPEND_SLASH` cannot redirect a POST without
 * losing its body, so every write through the proxy 500'd on it (B1).
 */
export function bffTargetPath(pathname: string): string {
  return pathname.replace(/^\/bff\/?/, '');
}

/**
 * The visitor's IP address, as our own edge proxy saw it.
 *
 * Nginx sets `X-Forwarded-For` with `$proxy_add_x_forwarded_for`, which
 * *appends* the address it accepted the connection from. The right-most entry
 * is therefore the real client and everything to its left is whatever the
 * browser chose to claim — so the right-most is the only one worth reading,
 * and it is the same entry Django's own `get_client_ip` trusts.
 *
 * `null` in development, where nothing sits in front of this server.
 */
export function clientIpFrom(request: Request): string | null {
  const chain = request.headers.get('X-Forwarded-For');
  if (!chain) return null;

  const seen = chain
    .split(',')
    .map((entry) => entry.trim())
    .filter(Boolean);

  return seen.at(-1) ?? null;
}

let warnedAboutProxySecret = false;

/**
 * Headers that tell Django which visitor this proxied call belongs to.
 *
 * Django cannot work it out for itself any more: every browser reaches it
 * through this server, so the address it sees is this machine, and its free
 * usage quota and application throttle would put the whole site in one bucket.
 * We state the address instead, and authenticate the claim with a shared
 * secret — an unauthenticated header would let anyone rotate buckets by
 * inventing an IP, which is precisely what those limits exist to stop.
 */
export function proxyIdentityHeaders(request: Request): Record<string, string> {
  const secret = process.env.BFF_PROXY_SECRET;

  if (!secret) {
    if (!warnedAboutProxySecret && process.env.NODE_ENV === 'production') {
      warnedAboutProxySecret = true;
      console.warn(
        '[bff] BFF_PROXY_SECRET is not set: Django will count every ' +
          'anonymous visitor as this server, so they share one free-usage ' +
          'allowance between them.'
      );
    }
    return {};
  }

  const ip = clientIpFrom(request);
  if (!ip) return {};

  return { 'X-Proxy-Auth': secret, 'X-Client-Ip': ip };
}
