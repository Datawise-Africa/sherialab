/**
 * Per-device anonymous id for the free-usage quota.
 *
 * A signed-out visitor is identified by a random id kept in localStorage and
 * sent as the `X-Anon-Id` header on every API request. The backend counts a
 * small daily allowance against it (see apps/chatbot/throttling.py) before
 * requiring an account. Using a header (not a cookie) means it works whatever
 * domains the frontend and API live on, with no third-party-cookie blocking.
 *
 * This is a soft nudge, not a security control — a determined user can clear
 * storage to reset it; the server's IP backstop covers that case.
 */

const STORAGE_KEY = 'dw_anon_id';

const randomId = (): string => {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID().replace(/-/g, '');
  }
  // Fallback for older environments.
  return (
    Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2)
  );
};

/**
 * Returns the device id, creating and persisting one on first use. Returns null
 * during server-side rendering (no localStorage) so no header is attached.
 */
export const getAnonId = (): string | null => {
  if (typeof window === 'undefined') return null;
  try {
    let id = window.localStorage.getItem(STORAGE_KEY);
    if (!id) {
      id = randomId();
      window.localStorage.setItem(STORAGE_KEY, id);
    }
    return id;
  } catch {
    // Private mode / storage disabled — fall back to the IP-based backstop.
    return null;
  }
};
