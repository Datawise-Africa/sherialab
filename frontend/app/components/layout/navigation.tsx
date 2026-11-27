/**
 * The public header.
 *
 * Signed-in navigation now lives in the app rail, so this only ever renders
 * for visitors: four destinations, one call to action. Everything that used to
 * make it crowded — the notification bell, the account dropdown with its seven
 * account destinations, the role dashboards — moved to the rail, where a
 * section can be withheld from an account instead of a link being greyed out.
 */

import React, { useState, useEffect } from 'react';
import { href, Link, useLocation } from 'react-router';
import {
  Home,
  MessageCircle,
  BookOpen,
  Landmark,
  LayoutDashboard,
  Scale,
  LogIn,
  Menu,
} from 'lucide-react';
import { Button } from '~/components/ui/button';
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from '~/components/ui/sheet';
import { useAccountRole, useAuthStore } from '~/features/auth';
import { useFeatures } from '~/lib/features';
import { cn } from '~/lib/utils';

const Navigation: React.FC = () => {
  const location = useLocation();
  const [isScrolled, setIsScrolled] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const { marketplace } = useFeatures();
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const { dashboardPath } = useAccountRole();

  useEffect(() => {
    const handleScroll = () => {
      setIsScrolled(globalThis.window.scrollY > 10);
    };
    globalThis.window.addEventListener('scroll', handleScroll);
    return () => globalThis.window.removeEventListener('scroll', handleScroll);
  }, []);

  // Close mobile menu on route change
  useEffect(() => {
    setIsMobileMenuOpen(false);
  }, [location.pathname]);

  const navItems = [
    { path: href('/'), label: 'Home', icon: Home },
    { path: href('/chatbot'), label: 'Chatbot', icon: MessageCircle },
    { path: href('/search'), label: 'Case Search', icon: BookOpen },
    { path: href('/constitution'), label: 'Constitution', icon: Landmark },
    ...(marketplace
      ? [
          {
            path: href('/find-legal-help'),
            label: 'Find a Lawyer',
            icon: Scale,
          },
        ]
      : []),
  ];

  return (
    <nav
      className={cn(
        // Only what actually changes on scroll. `transition-all` animates
        // every property including `font-size`, which the compositor cannot
        // take — Chrome attributed a 0.16 layout shift on this page to exactly
        // that animation.
        'sticky top-0 z-50 border-b border-brand-200/10 transition-[background-color,box-shadow,backdrop-filter] duration-500',
        isScrolled
          ? 'bg-brand-950/95 shadow-lg shadow-brand-950/10 backdrop-blur-md'
          : 'bg-brand-950'
      )}
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex h-16 items-center justify-between">
          <Link
            to={href('/')}
            className="group flex items-center space-x-3"
            onClick={() => setIsMobileMenuOpen(false)}
          >
            {/* Intrinsic size + a filled tile behind it: without them the
                mark occasionally painted as an empty ring on a client
                navigation, because the box was laid out before the bitmap was
                decoded and there was nothing behind it (G6). 512×512 is the
                file's real size, so the aspect ratio is reserved. */}
            <img
              src="/logo-icon.png"
              alt="Sheria Lab"
              width={512}
              height={512}
              decoding="async"
              className="h-10 w-10 rounded-xl bg-brand-800 shadow-2xl ring-1 ring-gold-400/25 transition-shadow duration-300 group-hover:ring-gold-400/50"
            />
            {/* The "Legal Research · Kenya" line lived here and wrapped to
                three lines the moment the bar got tight, dragging the whole
                header out of shape. A wordmark is a wordmark; the positioning
                line belongs in the hero, which already says it. */}
            <span className="hidden whitespace-nowrap text-xl font-light tracking-tight text-brand-50 sm:block">
              Sheria <span className="font-bold text-gold-300">Lab</span>
            </span>
          </Link>

          {/* Text only, one line each, and not shown until there is room for
              them. The icons doubled every label's width for no information —
              "Case Search" and "Find a Lawyer" were wrapping to two lines
              while the bar still had a logo, a tagline and a CTA to fit. */}
          <div className="hidden items-center gap-1 lg:flex">
            {navItems.map((item) => {
              const isActive = location.pathname === item.path;

              return (
                <Link
                  key={item.path}
                  to={item.path}
                  aria-current={isActive ? 'page' : undefined}
                  className={cn(
                    'whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition-colors duration-200',
                    isActive
                      ? 'bg-brand-400/10 text-brand-50'
                      : 'text-brand-100/85 hover:bg-brand-400/5 hover:text-brand-50'
                  )}
                >
                  {item.label}
                </Link>
              );
            })}
          </div>

          {/* The landing page is marketing for everyone, so a signed-in
              visitor sees it too — and inviting them to "Get Started" when
              they already have an account, with no way back into the product,
              is how the header used to read. */}
          <div className="hidden items-center gap-3 lg:flex">
            <Button
              asChild
              size="sm"
              className="whitespace-nowrap border-0 bg-gold-400 text-brand-950 shadow-lg shadow-brand-950/20 transition-colors duration-300 hover:bg-gold-300"
            >
              <Link to={isAuthenticated ? dashboardPath : href('/login')}>
                {isAuthenticated ? (
                  <>
                    <LayoutDashboard className="mr-2 h-4 w-4" />
                    Open dashboard
                  </>
                ) : (
                  <>
                    <LogIn className="mr-2 h-4 w-4" />
                    Get Started
                  </>
                )}
              </Link>
            </Button>
          </div>

          {/* Radix Dialog under the hood, so the collapsed menu comes with a
              focus trap, Escape-to-close, `aria-modal`, body scroll lock and
              focus returned to the trigger. The hand-rolled version was a
              `max-h` transition: links stayed in the tab order while collapsed,
              the page behind it scrolled, and Escape did nothing. */}
          <Sheet open={isMobileMenuOpen} onOpenChange={setIsMobileMenuOpen}>
            <SheetTrigger asChild>
              <button
                type="button"
                className="relative flex h-10 w-10 items-center justify-center rounded-lg border border-brand-200/15 bg-brand-400/10 transition-colors duration-200 hover:bg-brand-400/15 lg:hidden"
                aria-label="Open menu"
              >
                <Menu className="h-5 w-5 text-brand-50" />
              </button>
            </SheetTrigger>

            <SheetContent
              side="right"
              // The sheet's close button inherits `currentColor`, which is the
              // light-surface foreground — on this dark panel it rendered as an
              // empty outlined square.
              className="w-80 border-brand-200/10 bg-brand-950 p-0 [&>button]:text-brand-100 [&>button]:hover:text-brand-50 sm:max-w-sm"
            >
              <SheetHeader className="border-b border-brand-200/10 px-5 py-4">
                <SheetTitle className="text-left text-lg font-light tracking-tight text-brand-50">
                  Sheria <span className="font-bold text-gold-300">Lab</span>
                </SheetTitle>
              </SheetHeader>

              <nav className="flex-1 space-y-1 overflow-y-auto p-3">
                {navItems.map((item) => {
                  const Icon = item.icon;
                  const isActive = location.pathname === item.path;

                  return (
                    <Link
                      key={item.path}
                      to={item.path}
                      onClick={() => setIsMobileMenuOpen(false)}
                      aria-current={isActive ? 'page' : undefined}
                      className={cn(
                        'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
                        isActive
                          ? 'bg-brand-400/15 text-brand-50'
                          : 'text-brand-100/85 hover:bg-brand-400/10 hover:text-brand-50'
                      )}
                    >
                      {/* Icons earn their space here: the sheet is a list, not
                          a bar fighting for width. */}
                      <Icon className="h-4 w-4 shrink-0" />
                      {item.label}
                    </Link>
                  );
                })}
              </nav>

              <div className="border-t border-brand-200/10 p-3">
                <Button
                  asChild
                  className="w-full justify-start border-0 bg-gold-400 text-brand-950 hover:bg-gold-300"
                >
                  <Link
                    to={isAuthenticated ? dashboardPath : href('/login')}
                    onClick={() => setIsMobileMenuOpen(false)}
                  >
                    {isAuthenticated ? (
                      <>
                        <LayoutDashboard className="mr-3 h-4 w-4" />
                        Open dashboard
                      </>
                    ) : (
                      <>
                        <LogIn className="mr-3 h-4 w-4" />
                        Get Started
                      </>
                    )}
                  </Link>
                </Button>
              </div>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </nav>
  );
};

export default Navigation;
