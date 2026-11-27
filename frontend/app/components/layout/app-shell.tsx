/**
 * The signed-in shell: navigation rail, one-line top bar, content.
 *
 * The top bar holds a menu button below `lg`, the name of the current
 * destination, and the notification bell. Destinations themselves live in the
 * rail, so the bar does not grow a link every time the product does — but with
 * only the bell in it, and the wordmark hidden at `lg`, it was a blank white
 * strip carrying one badge.
 *
 * Mobile navigation is a Radix-backed Sheet rather than a hand-rolled panel:
 * focus trap, Escape-to-close and body scroll lock come with it, none of which
 * the previous drawer had.
 */

import { useEffect, useState } from 'react';
import { Outlet, useLocation } from 'react-router';
import { Menu, Scale } from 'lucide-react';

import { AppSidebar, AppSidebarBody } from '~/components/layout/app-sidebar';
import { buildNavSections } from '~/components/layout/app-nav';
import { useAccountRole, useAuthStore } from '~/features/auth';
import { SkipLink } from '~/components/skip-link';
import { NotificationBell } from '~/components/layout/notification-bell';
import { UtilityBar } from '~/components/layout/utility-bar';
import {
  Sheet,
  SheetContent,
  SheetTitle,
  SheetTrigger,
} from '~/components/ui/sheet';
import { useFeatures } from '~/lib/features';

export function AppShell() {
  const location = useLocation();
  const [navOpen, setNavOpen] = useState(false);
  const { marketplace } = useFeatures();
  const user = useAuthStore((state) => state.user);
  const { accountType, isProfessional, isRoleKnown, dashboardPath } =
    useAccountRole();

  // The bar carried a bell and nothing else — at `lg` the wordmark is hidden
  // too, so it read as a blank white strip with one badge in it. Naming the
  // current destination is the one thing a top bar owes you, and the nav
  // config already knows every label; longest match so a child route
  // (`/marketplace/requests/:id`) still resolves to its parent.
  const currentLabel = (() => {
    const items = buildNavSections({
      accountType,
      isProfessional,
      isRoleKnown,
      dashboardPath,
      isSuperuser: Boolean(user?.is_superuser),
      marketplace,
    }).flatMap((section) => section.items);

    let best: { to: string; label: string } | null = null;
    for (const item of items) {
      const isMatch =
        location.pathname === item.to ||
        location.pathname.startsWith(`${item.to}/`);
      if (isMatch && (!best || item.to.length > best.to.length)) best = item;
    }
    return best?.label ?? '';
  })();

  // A tap that navigates should also dismiss the sheet it was tapped in.
  useEffect(() => {
    setNavOpen(false);
  }, [location.pathname]);

  return (
    <div className="min-h-screen bg-background">
      <SkipLink />
      <AppSidebar />

      <div className="lg:pl-64">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-brand-900/10 bg-background/95 px-4 backdrop-blur sm:px-6">
          <Sheet open={navOpen} onOpenChange={setNavOpen}>
            <SheetTrigger asChild>
              <button
                type="button"
                aria-label="Open navigation"
                className="text-brand-900/70 hover:text-brand-950 lg:hidden"
              >
                <Menu className="h-5 w-5" />
              </button>
            </SheetTrigger>
            <SheetContent
              side="left"
              showCloseButton={false}
              className="w-72 p-0 sm:max-w-72"
            >
              <SheetTitle className="sr-only">Navigation</SheetTitle>
              <AppSidebarBody onNavigate={() => setNavOpen(false)} />
            </SheetContent>
          </Sheet>

          <span className="flex items-center gap-2 lg:hidden">
            <Scale className="h-4 w-4 text-brand-700" />
            <span className="text-sm font-semibold text-brand-950">
              Sheria <span className="text-gold-600">Lab</span>
            </span>
          </span>

          {currentLabel && (
            <span className="hidden text-sm font-medium text-brand-950 lg:inline">
              {currentLabel}
            </span>
          )}

          <div className="ml-auto flex items-center gap-2">
            {marketplace && <NotificationBell tone="light" />}
          </div>
        </header>

        <main id="main" className="min-h-[calc(100vh-3.5rem)]">
          <Outlet />
        </main>

        <UtilityBar />
      </div>
    </div>
  );
}
