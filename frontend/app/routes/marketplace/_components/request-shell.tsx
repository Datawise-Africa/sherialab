/**
 * Shared furniture for the request screens.
 *
 * `RequireAuth` gates client-side rather than redirecting: auth state lives in
 * a redux-persist slice that only rehydrates in the browser, so a server-side
 * redirect would fire for signed-in users too. Rendering a prompt that the
 * hydrated app replaces is the honest version of that constraint.
 */

import type { ReactNode } from 'react';
import { href, Link, useLocation } from 'react-router';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '~/components/ui/empty';
import { Inbox, Lock, LogIn } from 'lucide-react';
import { useAuthStore } from '~/features/auth';
import { Protect } from '~/components/auth/protect';
import type { RequestStatus } from '~/lib/types/marketplace';
import { appendReturnTo } from '~/lib/utils/safe-return';
import { cn } from '~/lib/utils';
import { formatDate } from '~/lib/utils/date';

export function RequireAuth({
  title,
  description,
  children,
}: Readonly<{ title: string; description: string; children: ReactNode }>) {
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const location = useLocation();

  if (isAuthenticated) return <>{children}</>;

  const returnTo = `${location.pathname}${location.search}`;

  return (
    <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6 lg:px-8">
      <Empty className="rounded-2xl border border-brand-800/10 bg-white/60">
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <LogIn className="h-5 w-5" />
          </EmptyMedia>
          <EmptyTitle>{title}</EmptyTitle>
          <EmptyDescription>{description}</EmptyDescription>
        </EmptyHeader>
        <Button asChild>
          <Link to={appendReturnTo('/login', returnTo)}>Sign in</Link>
        </Button>
      </Empty>
    </div>
  );
}

/**
 * Status colours carry meaning, so they are fixed per status rather than
 * themed: `accepted` is the only good outcome, `pending` is the only one still
 * waiting on someone.
 */
const STATUS_STYLES: Record<RequestStatus, string> = {
  pending: 'bg-amber-100 text-amber-900 border-amber-200',
  accepted: 'bg-emerald-100 text-emerald-900 border-emerald-200',
  declined: 'bg-rose-100 text-rose-900 border-rose-200',
  cancelled: 'bg-slate-100 text-slate-700 border-slate-200',
  completed: 'bg-sky-100 text-sky-900 border-sky-200',
  expired: 'bg-slate-100 text-slate-700 border-slate-200',
};

/**
 * Gate a professional-only surface on the account's role.
 *
 * This is a UX gate, not access control: the API is what actually enforces
 * this — the inbox only ever returns rows addressed to you, and the invitation
 * endpoint refuses an account with no professional profile. Hiding the entry
 * point in the rail is not protection either, since the URL is still typeable.
 * What this fixes is what a client used to get by typing it: a fully rendered
 * advocate screen that either sat empty or explained the problem below the
 * fold, after the form.
 *
 * Renders nothing decisive while the role is still resolving — `client` is the
 * store's default, and treating "not loaded yet" as "not an advocate" would
 * flash this at the advocates it is meant to let through.
 */
export function RequireProfessional({
  title,
  description,
  children,
}: Readonly<{ title: string; description: string; children: ReactNode }>) {
  return (
    <Protect
      require="professional"
      fallback={
        <div className="mx-auto max-w-3xl px-4 py-16 sm:px-6 lg:px-8">
          <Empty className="rounded-2xl border border-brand-800/10 bg-white/60">
            <EmptyHeader>
              <EmptyMedia variant="icon">
                <Lock />
              </EmptyMedia>
              <EmptyTitle>{title}</EmptyTitle>
              <EmptyDescription>{description}</EmptyDescription>
            </EmptyHeader>
            <Button asChild>
              <Link to={href('/join-marketplace')}>
                Join as an advocate or firm
              </Link>
            </Button>
          </Empty>
        </div>
      }
    >
      {children}
    </Protect>
  );
}

export function RequestStatusBadge({
  status,
  label,
  className,
}: Readonly<{ status: RequestStatus; label?: string; className?: string }>) {
  return (
    <Badge
      variant="outline"
      className={cn('border font-medium', STATUS_STYLES[status], className)}
    >
      {label ?? status}
    </Badge>
  );
}

export function RequestsEmpty({
  title,
  description,
}: Readonly<{ title: string; description: string }>) {
  return (
    <Empty className="rounded-2xl border border-brand-800/10 bg-white/60">
      <EmptyHeader>
        <EmptyMedia variant="icon">
          <Inbox className="h-5 w-5" />
        </EmptyMedia>
        <EmptyTitle>{title}</EmptyTitle>
        <EmptyDescription>{description}</EmptyDescription>
      </EmptyHeader>
    </Empty>
  );
}

export function RequestListSkeleton() {
  return (
    <div className="space-y-4">
      {[0, 1, 2].map((key) => (
        <div
          key={key}
          className="h-28 animate-pulse rounded-xl border border-brand-800/10 bg-white/50"
        />
      ))}
    </div>
  );
}

/**
 * Dates are shown as calendar dates — the hour adds nothing here.
 *
 * Re-exported rather than re-implemented: this was a fourth copy of the same
 * `en-KE`, day/short-month/year formatter (PS12).
 */
export const formatRequestDate = formatDate;
