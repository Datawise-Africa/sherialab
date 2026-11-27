/**
 * Shared furniture for the two public profile pages.
 *
 * The not-found state is worth a note: the API returns 404 for a profile that
 * is suspended, rejected or still a draft — deliberately indistinguishable from
 * one that never existed, so nobody can use the page to confirm that a given
 * advocate applied and was turned down. The copy here has to hold that line
 * too: it says the profile is unavailable, never *why*.
 */

import type { LucideIcon } from 'lucide-react';
import { Link } from 'react-router';
import { SearchX } from 'lucide-react';
import { Button } from '~/components/ui/button';

export function Section({
  title,
  icon: Icon,
  children,
}: Readonly<{
  title: string;
  icon?: LucideIcon;
  children: React.ReactNode;
}>) {
  return (
    <section>
      <h2 className="flex items-center gap-2 pb-4 text-lg font-light text-brand-950">
        {Icon && <Icon className="h-4 w-4 text-brand-700/40" aria-hidden />}
        {title}
      </h2>
      {children}
    </section>
  );
}

export function ProfileSkeleton() {
  return (
    <div className="min-h-screen bg-brand-50/40">
      <div className="border-b border-brand-800/10 bg-brand-950">
        <div className="mx-auto flex max-w-5xl gap-5 px-4 py-10 sm:px-6 lg:px-8">
          <div className="h-24 w-24 animate-pulse rounded-full bg-brand-400/10 sm:h-28 sm:w-28" />
          <div className="flex-1 space-y-3 pt-2">
            <div className="h-7 w-64 animate-pulse rounded bg-brand-400/10" />
            <div className="h-4 w-40 animate-pulse rounded bg-brand-400/10" />
            <div className="h-4 w-56 animate-pulse rounded bg-brand-400/10" />
          </div>
        </div>
      </div>
      <div className="mx-auto max-w-5xl space-y-4 px-4 py-8 sm:px-6 lg:px-8">
        {[0, 1, 2].map((key) => (
          <div
            key={key}
            className="h-32 animate-pulse rounded-xl border border-brand-800/10 bg-white/50"
          />
        ))}
      </div>
    </div>
  );
}

export function ProfileNotFound({
  title,
  description,
}: Readonly<{ title: string; description: string }>) {
  return (
    <div className="flex min-h-[60vh] items-center justify-center bg-brand-50/40 px-4">
      <div className="max-w-md text-center">
        <SearchX className="mx-auto h-10 w-10 text-brand-700/25" aria-hidden />
        <h1 className="mt-4 text-xl font-light text-brand-950">{title}</h1>
        <p className="mt-2 text-sm text-brand-900/65">{description}</p>
        <Button
          asChild
          variant="ghost"
          className="mt-6 border border-brand-800/10 text-brand-900/70 hover:bg-brand-500/10 hover:text-brand-950"
        >
          <Link to="/find-legal-help">Back to search</Link>
        </Button>
      </div>
    </div>
  );
}
