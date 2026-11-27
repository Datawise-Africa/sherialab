/**
 * The signed-in navigation rail.
 *
 * Three zones, top to bottom: brand, the role-grouped destinations, and the
 * account. Everything an account can reach lives here, which is what lets the
 * top bar stay a single line and the account menu stop being a catch-all.
 *
 * Rendered directly as a fixed rail on desktop; the mobile sheet reuses the
 * same body so the two can never drift apart.
 */

import { href, Link, NavLink, useLocation, useNavigate } from 'react-router';
import { LogOut, Scale, Settings } from 'lucide-react';

import { buildNavSections, type NavItem } from '~/components/layout/app-nav';
import ChatSidebar from '~/components/chat-sidebar';
import { Button } from '~/components/ui/button';
import {
  useAccountRole,
  useAuthStore,
  useLogoutMutation,
} from '~/features/auth';
import { useFeatures } from '~/lib/features';
import { cn } from '~/lib/utils';
import { getInitials } from '~/lib/utils/text';

function isItemActive(item: NavItem, pathname: string): boolean {
  const [path] = item.to.split('?');
  if (item.prefix) return pathname === path || pathname.startsWith(`${path}/`);
  return pathname === path;
}

export function AppSidebarBody({
  onNavigate,
  collapsed = false,
}: Readonly<{
  onNavigate?: () => void;
  /**
   * Icon-only rail. Collapsing must not mean *hiding*: the chat page used to
   * unmount the rail entirely, which left the surface with no way out of it.
   */
  collapsed?: boolean;
}>) {
  const location = useLocation();
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const fullName = [user?.first_name, user?.last_name]
    .filter(Boolean)
    .join(' ')
    .trim();
  const clearAuth = useAuthStore((state) => state.clearAuth);
  const { accountType, isProfessional, isRoleKnown, dashboardPath } =
    useAccountRole();
  const logout = useLogoutMutation();
  const onChat = location.pathname === href('/chatbot');
  const { marketplace } = useFeatures();

  const sections = buildNavSections({
    accountType,
    isProfessional,
    isRoleKnown,
    dashboardPath,
    isSuperuser: Boolean(user?.is_superuser),
    marketplace,
  });

  const handleSignOut = async () => {
    // Through the mutation so the server clears the cookie; clearing the store
    // by itself would leave a session the next page load would pick right back
    // up.
    await logout.mutateAsync().catch(() => {
      // A failed call must not strand someone signed in on this device.
    });
    clearAuth();
    onNavigate?.();
    navigate(href('/'), { replace: true });
  };

  return (
    <div className="flex h-full flex-col bg-brand-950 text-brand-50">
      <Link
        to={href('/')}
        onClick={onNavigate}
        // The title supplies the brand name when the wordmark is hidden and
        // stays redundant with the visible wordmark when the text is shown.
        title={collapsed ? 'Sheria Lab' : undefined}
        className={cn(
          'flex items-center gap-3 border-b border-brand-200/10 py-4',
          collapsed ? 'justify-center px-2' : 'px-4'
        )}
      >
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-brand-200/15 bg-brand-400/10">
          <Scale className="h-4 w-4 text-brand-100" />
        </span>
        {!collapsed && (
          <span className="text-base font-light tracking-tight">
            Sheria <span className="font-bold text-gold-300">Lab</span>
          </span>
        )}
      </Link>

      {/* On the chat route the rail also carries the chats, the way the
          products this is measured against do it: one rail with the primary
          destinations above and the history below. The chat page used to hold
          its own second sidebar, which had no way back to the rest of the app
          — from `/chatbot` a signed-in person was stuck with browser back. */}
      <nav
        className={cn(
          'overflow-y-auto px-3 py-4',
          onChat ? 'flex-shrink-0' : 'flex-1'
        )}
      >
        {sections.map((section) => (
          <div key={section.label} className="mb-5 last:mb-0">
            {collapsed ? (
              <span className="sr-only">{section.label}</span>
            ) : (
              <p className="px-3 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-brand-100/70">
                {section.label}
              </p>
            )}
            <div className="space-y-0.5">
              {section.items.map((item) => (
                <NavLink
                  key={`${section.label}-${item.to}`}
                  to={item.to}
                  onClick={onNavigate}
                  aria-current={
                    isItemActive(item, location.pathname) ? 'page' : undefined
                  }
                  title={collapsed ? item.label : undefined}
                  className={cn(
                    'flex items-center rounded-lg text-sm font-medium transition-colors',
                    collapsed
                      ? 'justify-center px-2 py-2.5'
                      : 'gap-3 px-3 py-2',
                    isItemActive(item, location.pathname)
                      ? 'bg-brand-400/15 text-brand-50'
                      : 'text-brand-100/85 hover:bg-brand-400/10 hover:text-brand-50'
                  )}
                >
                  <item.icon className="h-4 w-4 shrink-0" />
                  {collapsed ? (
                    <span className="sr-only">{item.label}</span>
                  ) : (
                    <span className="truncate">{item.label}</span>
                  )}
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>

      {onChat && !collapsed && (
        <div className="flex min-h-0 flex-1 flex-col border-t border-brand-200/10 pt-1">
          <p className="px-6 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wider text-brand-100/70">
            Chats
          </p>
          <div className="min-h-0 flex-1">
            <ChatSidebar tone="dark" />
          </div>
        </div>
      )}

      <div className="border-t border-brand-200/10 p-3">
        <Link
          to={href('/profile')}
          onClick={onNavigate}
          title={collapsed ? (user?.email ?? 'Account') : undefined}
          className={cn(
            'flex items-center rounded-lg py-2 transition-colors hover:bg-brand-400/10',
            collapsed ? 'justify-center px-1' : 'gap-3 px-2'
          )}
        >
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-400/20 text-xs font-semibold uppercase">
            {/* The name now arrives with the session, so the avatar is initials
                rather than the first letter of an email address (C5). */}
            {fullName
              ? getInitials(fullName)
              : (user?.email ?? 'A').slice(0, 1)}
          </span>
          {!collapsed && (
            <>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium">
                  {fullName || 'Account'}
                </span>
                <span
                  className="block truncate text-xs text-brand-100/70"
                  title={user?.email}
                >
                  {user?.email}
                </span>
              </span>
              <Settings className="h-4 w-4 shrink-0 text-brand-100/70" />
            </>
          )}
        </Link>
        <Button
          variant="ghost"
          size="sm"
          onClick={handleSignOut}
          title={collapsed ? 'Sign out' : undefined}
          className={cn(
            'mt-1 w-full text-brand-100/85 hover:bg-brand-400/10 hover:text-brand-50',
            collapsed ? 'justify-center px-0' : 'justify-start'
          )}
        >
          <LogOut className="h-4 w-4" />
          {collapsed ? <span className="sr-only">Sign out</span> : 'Sign out'}
        </Button>
      </div>
    </div>
  );
}

export function AppSidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 lg:block">
      <AppSidebarBody />
    </aside>
  );
}
