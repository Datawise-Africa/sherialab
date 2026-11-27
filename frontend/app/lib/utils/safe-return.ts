/**
 * Helpers for "send the user back where they were" after auth.
 *
 * A `returnTo` value travels through the URL, so it must be treated as
 * untrusted: only same-app absolute paths are allowed. Protocol-relative
 * (`//evil.com`) and absolute URLs are rejected to avoid an open redirect.
 */

export function sanitizeReturnTo(
  value: string | null | undefined
): string | null {
  if (!value) return null;
  // Must be an internal absolute path ("/search?..."), not "//host" or "/\host".
  if (
    !value.startsWith('/') ||
    value.startsWith('//') ||
    value.startsWith('/\\')
  ) {
    return null;
  }
  return value;
}

/** Append `?returnTo=…` (or `&returnTo=…`) to a path when one is present. */
export function appendReturnTo(
  path: string,
  returnTo: string | null | undefined
): string {
  const safe = sanitizeReturnTo(returnTo);
  if (!safe) return path;
  const sep = path.includes('?') ? '&' : '?';
  return `${path}${sep}returnTo=${encodeURIComponent(safe)}`;
}
