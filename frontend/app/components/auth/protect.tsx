/**
 * One gate for every protected surface.
 *
 * **This is not access control.** The API is what enforces access; a hidden
 * nav item certainly is not protection, since the URL stays typeable. What
 * this decides is what a person *sees* when they reach a page they cannot use:
 * a redirect when they are not signed in, an explanation when they are signed
 * in but the surface belongs to another role.
 *
 * It has to run in the browser, not in a loader. The session lives in a
 * redux-persist slice in localStorage, so the server cannot see it — a loader
 * redirect would fire for signed-in users too. Moving the token to an
 * httpOnly cookie is what would let this become `redirect()` in a loader, and
 * would also kill the signed-out flash on first paint (G1/L2). Until then,
 * client-side is the honest version.
 */

import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router';

import { LoadingIndicator } from '~/components/loading-indicator';
import { useAccountRole } from '~/features/auth';
import { useIsClient } from '~/hooks/use-is-client';
import { appendReturnTo } from '~/lib/utils/safe-return';
import { useAppSelector } from '~/store/hooks';

export type ProtectRequirement = 'auth' | 'professional' | 'superuser';

export function Protect({
  require = 'auth',
  fallback,
  children,
}: Readonly<{
  require?: ProtectRequirement;
  /** Shown instead of a redirect when the requirement is a role, not a session. */
  fallback?: ReactNode;
  children: ReactNode;
}>) {
  const isClient = useIsClient();
  const location = useLocation();
  const isAuthenticated = useAppSelector((state) => state.auth.isAuthenticated);
  const isSuperuser = useAppSelector((state) =>
    Boolean(state.auth.user?.is_superuser)
  );
  const { isProfessional, isRoleKnown } = useAccountRole();

  // Rehydration has not happened yet: every answer here would be a guess.
  if (!isClient) return <LoadingIndicator />;

  if (!isAuthenticated) {
    return (
      <Navigate
        to={appendReturnTo('/login', `${location.pathname}${location.search}`)}
        replace
      />
    );
  }

  if (require === 'superuser' && !isSuperuser) {
    return fallback ? <>{fallback}</> : <Navigate to="/" replace />;
  }

  if (require === 'professional') {
    // `client` is the store's default, so "not loaded yet" must not be read as
    // "not an advocate" — that flashes the wall at the people it should admit.
    if (!isRoleKnown) return <LoadingIndicator />;
    if (!isProfessional) {
      return fallback ? <>{fallback}</> : <Navigate to="/" replace />;
    }
  }

  return <>{children}</>;
}
