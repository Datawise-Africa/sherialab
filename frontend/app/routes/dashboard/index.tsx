/**
 * `/dashboard` — the one dashboard URL that works for everybody.
 *
 * There is no shared dashboard: a client tracks requests they sent, an advocate
 * works an inbox of requests received, and a firm admin does that across a team.
 * Rather than build a fourth page that guesses, this route reads the account
 * type and forwards to the dashboard that account actually owns, so links,
 * bookmarks and the nav can all point at `/dashboard` without knowing the role.
 */

import { Navigate } from 'react-router';
import { Protect } from '~/components/auth/protect';
import { LoadingIndicator } from '~/components/loading-indicator';
import { useAccountRole } from '~/features/auth';
import { generateSEOTags } from '~/lib/utils/seo';
import { requireSession } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'Dashboard',
    description:
      'Your Sheria Lab dashboard — legal requests, conversations and reviews.',
  });
}

function DashboardRedirect() {
  const { dashboardPath, isRoleKnown } = useAccountRole();

  // Wait for a real role before forwarding. `dashboardPath` always has a value
  // — it defaults to the client dashboard — so redirecting on it alone sent
  // advocates and firm admins to the wrong page whenever the profile fetch had
  // not landed yet. `replace` makes that especially unkind: the correct URL is
  // never in history, so Back cannot undo it.
  if (!isRoleKnown || !dashboardPath) return <LoadingIndicator />;

  return <Navigate to={dashboardPath} replace />;
}

export default function Dashboard() {
  return (
    <Protect>
      <DashboardRedirect />
    </Protect>
  );
}

/**
 * Refused on the server, before this route renders a byte.
 *
 * `.server` so it never reaches the browser bundle. The in-page guard stays as
 * the answer for a client-side navigation; this is what stops a typed URL from
 * rendering the surface at all, rather than showing it and bouncing.
 */
export const middleware = [requireSession];
