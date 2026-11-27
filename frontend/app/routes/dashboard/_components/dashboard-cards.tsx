/**
 * Shared furniture for the marketplace dashboards.
 *
 * These screens are deliberately thin: every number here is already available
 * from a list endpoint, and every card links to the screen that owns the
 * detail. A dashboard that reimplements the inbox is a second inbox to keep
 * correct.
 *
 * The counts matter more than usual right now — there is no notification
 * infrastructure in the repo, so a badge on login is genuinely how someone
 * learns their request was answered or their profile approved.
 */

import type { ReactNode } from 'react';
import { Link } from 'react-router';
import type { LucideIcon } from 'lucide-react';
import { ArrowRight } from 'lucide-react';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { cn } from '~/lib/utils';

export function DashboardHeader({
  title,
  subtitle,
  action,
}: Readonly<{ title: string; subtitle: string; action?: ReactNode }>) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-3 pb-6">
      <div>
        <h1 className="text-2xl font-light tracking-tight text-brand-950">
          {title}
        </h1>
        <p className="mt-1 text-sm text-brand-900/65">{subtitle}</p>
      </div>
      {action}
    </header>
  );
}

/**
 * A count that links somewhere. `highlight` is for numbers that mean someone is
 * waiting on you — it should be rare enough to still read as urgent.
 */
export function StatCard({
  label,
  value,
  to,
  icon: Icon,
  highlight = false,
  isLoading = false,
}: Readonly<{
  label: string;
  value: number;
  to: string;
  icon: LucideIcon;
  highlight?: boolean;
  isLoading?: boolean;
}>) {
  return (
    <Link to={to} className="block">
      <Card
        className={cn(
          'h-full border-brand-800/10 transition-shadow duration-200 hover:shadow-md',
          highlight && value > 0 && 'border-amber-300 bg-amber-50/50'
        )}
      >
        <CardContent className="p-4">
          <div className="flex items-start justify-between gap-2">
            <Icon
              className={cn(
                'h-4 w-4',
                highlight && value > 0 ? 'text-amber-600' : 'text-brand-900/65'
              )}
              aria-hidden
            />
            <ArrowRight className="h-3.5 w-3.5 text-brand-900/25" aria-hidden />
          </div>
          <p className="mt-3 text-2xl font-light text-brand-950">
            {isLoading ? '—' : value}
          </p>
          <p className="mt-0.5 text-xs text-brand-900/65">{label}</p>
        </CardContent>
      </Card>
    </Link>
  );
}

export function PanelCard({
  title,
  action,
  children,
}: Readonly<{ title: string; action?: ReactNode; children: ReactNode }>) {
  return (
    <Card className="border-brand-800/10">
      <CardContent className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3">
          <h2 className="text-sm font-medium text-brand-950">{title}</h2>
          {action}
        </div>
        {children}
      </CardContent>
    </Card>
  );
}

export function EmptyLine({ children }: Readonly<{ children: ReactNode }>) {
  return <p className="text-sm text-brand-900/65">{children}</p>;
}

/**
 * Shown when a dashboard could not load what it needs.
 *
 * This exists to keep "we could not ask" distinct from "the answer is no". A
 * failed request used to fall through to `NoProfilePrompt`, which told verified
 * advocates they had no profile — the one thing they know to be false, and the
 * fastest way to lose their trust in the rest of the page.
 */
export function LoadFailed({
  title,
  body,
  onRetry,
  isRetrying,
}: Readonly<{
  title: string;
  body: string;
  onRetry: () => void;
  isRetrying?: boolean;
}>) {
  return (
    <Card className="border-brand-800/10">
      <CardContent className="p-8 text-center">
        <p className="text-base font-medium text-brand-950">{title}</p>
        <p className="mx-auto mt-1.5 max-w-md text-sm text-brand-900/65">
          {body}
        </p>
        <Button
          variant="outline"
          className="mt-5"
          onClick={onRetry}
          disabled={isRetrying}
        >
          {isRetrying ? 'Retrying…' : 'Try again'}
        </Button>
      </CardContent>
    </Card>
  );
}

/**
 * The prompt shown to someone who has no professional profile at all. Not an
 * error state — most accounts are clients, and that is the normal case.
 */
export function NoProfilePrompt({
  title,
  body,
  cta,
  to,
}: Readonly<{ title: string; body: string; cta: string; to: string }>) {
  return (
    <Card className="border-brand-800/10">
      <CardContent className="p-8 text-center">
        <p className="text-base font-medium text-brand-950">{title}</p>
        <p className="mx-auto mt-1.5 max-w-md text-sm text-brand-900/65">
          {body}
        </p>
        <Button asChild className="mt-5">
          <Link to={to}>{cta}</Link>
        </Button>
      </CardContent>
    </Card>
  );
}

/**
 * Status chip for a profile under moderation. Kept blunt about the one thing
 * people get wrong: approval is an administrator's act, never automatic.
 */
export function ProfileStatusChip({ status }: Readonly<{ status: string }>) {
  const styles: Record<string, string> = {
    draft: 'bg-slate-100 text-slate-700',
    submitted: 'bg-amber-100 text-amber-900',
    under_review: 'bg-sky-100 text-sky-900',
    approved: 'bg-emerald-100 text-emerald-900',
    rejected: 'bg-rose-100 text-rose-900',
    suspended: 'bg-orange-100 text-orange-900',
  };

  return (
    <Badge className={styles[status] ?? 'bg-slate-100 text-slate-700'}>
      {status.replace(/_/g, ' ')}
    </Badge>
  );
}
