import { href, Outlet, useLocation, useRouteLoaderData } from 'react-router';

import { AppShell } from '~/components/layout/app-shell';
import { Footer, Navigation } from '~/components/layout';
import { SkipLink } from '~/components/skip-link';
import { useAuthStore } from '~/features/auth';

/**
 * Some pages are the marketing site whoever is looking at them.
 *
 * The landing page is a full-bleed pitch — hero, "Ask Sheria Lab", the
 * repository stats, "Real Cases, Real Courts". Putting a navigation rail
 * beside it squeezes the pitch into two thirds of the screen and reads as an
 * app that forgot to build a home screen. The policy pages are the same: a
 * document, not a workspace.
 *
 * Signing in should eventually land on a real home — recent chats, saved
 * cases, what is waiting on you — and *that* page earns the rail. Until it
 * exists, `/` stays the marketing page for everyone (H1 in `ux-match.md`).
 */
const marketingRoutes = new Set<string>([href('/'), href('/privacy')]);

export default function RootLayout() {
  // The server already read the session cookie, so the first paint can pick
  // the right shell instead of rendering the signed-out one and swapping after
  // hydration. The store is still consulted because a client-side sign-in has
  // no new loader data until something revalidates.
  const rootData = useRouteLoaderData('root') as
    | { user?: { id: string } | null }
    | undefined;
  const storeAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const isAuthenticated = Boolean(rootData?.user) || storeAuthenticated;
  const location = useLocation();

  const isMarketing = marketingRoutes.has(location.pathname);

  if (isAuthenticated && !isMarketing) return <AppShell />;

  return (
    <div className="flex min-h-screen flex-col">
      <SkipLink />
      <Navigation />
      <main id="main" className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}
