/**
 * `/dashboard/client` — where a client picks up whatever moved (spec §82).
 *
 * With no notification infrastructure in the repo, this page *is* the
 * notification: the counts here are how someone learns an advocate accepted
 * their request or replied. Everything links to the screen that owns the
 * detail rather than restating it.
 */

import { Link } from 'react-router';
import { MessageSquare, Send, Star } from 'lucide-react';
import { Button } from '~/components/ui/button';
import {
  useConversationsQuery,
  useEligibleEngagementsQuery,
  useOutboxQuery,
} from '~/features/marketplace';
import { generateSEOTags } from '~/lib/utils/seo';

import { RequireAuth } from '~/routes/marketplace/_components/request-shell';
import {
  DashboardHeader,
  EmptyLine,
  PanelCard,
  StatCard,
} from './_components/dashboard-cards';
import { requireClient } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'My Legal Dashboard',
    description:
      'Track your legal requests, conversations and reviews on Sheria Lab.',
    url: '/dashboard/client',
  });
}

function ClientDashboard() {
  const outbox = useOutboxQuery();
  const conversations = useConversationsQuery();
  const eligible = useEligibleEngagementsQuery();

  const requests = outbox.data?.results ?? [];
  const pending = requests.filter((r) => r.status === 'pending').length;
  const unread = conversations.data?.total_unread ?? 0;
  const reviewable = eligible.data ?? [];
  // "Once an advocate accepts your request" is only true before one has. Past
  // that point an empty list means the reviews are written, not pending.
  const hasBeenAccepted = requests.some(
    (request) => request.status === 'accepted' || request.status === 'completed'
  );

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
      <DashboardHeader
        title="Your legal dashboard"
        subtitle="Requests you have sent, conversations in progress, and anything waiting on you."
        action={
          <Button asChild>
            <Link to="/find-legal-help">Find a lawyer</Link>
          </Button>
        }
      />

      <div className="grid grid-cols-2 gap-3 pb-6 sm:grid-cols-3">
        <StatCard
          label="Awaiting a reply"
          value={pending}
          to="/marketplace/requests"
          icon={Send}
          isLoading={outbox.isLoading}
        />
        <StatCard
          label="Unread messages"
          value={unread}
          to="/marketplace/conversations"
          icon={MessageSquare}
          highlight
          isLoading={conversations.isLoading}
        />
        <StatCard
          label="Reviews you can leave"
          value={reviewable.length}
          to="/marketplace/reviews"
          icon={Star}
          isLoading={eligible.isLoading}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <PanelCard
          title="Recent requests"
          action={
            <Button asChild variant="ghost" size="sm">
              <Link to="/marketplace/requests">View all</Link>
            </Button>
          }
        >
          {outbox.isLoading ? (
            <EmptyLine>Loading…</EmptyLine>
          ) : requests.length === 0 ? (
            <EmptyLine>
              You haven&apos;t contacted anyone yet. Browsing and contacting are
              both free.
            </EmptyLine>
          ) : (
            <ul className="space-y-2">
              {requests.slice(0, 4).map((request) => (
                <li key={request.id}>
                  <Link
                    to={`/marketplace/requests/${request.id}`}
                    className="block rounded-lg border border-brand-800/10 p-3 transition-colors duration-150 hover:border-brand-800/25"
                  >
                    <p className="truncate text-sm font-medium text-brand-950">
                      {request.title}
                    </p>
                    <p className="mt-0.5 text-xs text-brand-900/65">
                      {request.target.name} · {request.status_display}
                    </p>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </PanelCard>

        <PanelCard
          title="Waiting for your review"
          action={
            <Button asChild variant="ghost" size="sm">
              <Link to="/marketplace/reviews">View all</Link>
            </Button>
          }
        >
          {eligible.isLoading ? (
            <EmptyLine>Loading…</EmptyLine>
          ) : reviewable.length === 0 ? (
            <EmptyLine>
              {hasBeenAccepted
                ? 'You are up to date — every advocate who took your request has been reviewed.'
                : 'Nothing to review yet. Once an advocate accepts your request you can review how it went.'}
            </EmptyLine>
          ) : (
            <ul className="space-y-2">
              {reviewable.slice(0, 4).map((engagement) => (
                <li
                  key={engagement.id}
                  className="rounded-lg border border-gold-400/40 bg-gold-50/40 p-3"
                >
                  <p className="truncate text-sm font-medium text-brand-950">
                    {engagement.professional.name}
                  </p>
                  <p className="mt-0.5 text-xs text-brand-900/65">
                    {engagement.title}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </PanelCard>
      </div>
    </div>
  );
}

export default function ClientDashboardPage() {
  return (
    <div className="min-h-screen bg-brand-50/40">
      <RequireAuth
        title="Sign in to see your dashboard"
        description="Your requests and conversations are private to your account."
      >
        <ClientDashboard />
      </RequireAuth>
    </div>
  );
}

/**
 * Refused on the server, before this route renders a byte.
 *
 * `.server` so it never reaches the browser bundle. The in-page guard stays as
 * the answer for a client-side navigation; this is what stops a typed URL from
 * rendering the surface at all, rather than showing it and bouncing.
 */
export const middleware = [requireClient];
