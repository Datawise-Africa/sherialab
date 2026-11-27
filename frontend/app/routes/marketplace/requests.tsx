/**
 * `/marketplace/requests` — the client's outbox (spec §82).
 *
 * Everything the client has sent, newest first. There is no notification
 * channel yet backend-side, so this list *is* how a client learns they were
 * accepted — it refetches on focus rather than waiting to be told.
 */

import { useState } from 'react';
import { Link } from 'react-router';
import { ArrowRight, MessageSquare } from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { useOutboxQuery } from '~/features/marketplace';
import type { RequestStatus } from '~/lib/types/marketplace';
import { generateSEOTags } from '~/lib/utils/seo';
import { cn } from '~/lib/utils';

import {
  formatRequestDate,
  RequestListSkeleton,
  RequestsEmpty,
  RequestStatusBadge,
  RequireAuth,
} from './_components/request-shell';
import { requireClient } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'My Legal Requests',
    description:
      'Track the legal requests you have sent to advocates and law firms on Sheria Lab.',
    url: '/marketplace/requests',
  });
}

const FILTERS: { value?: RequestStatus; label: string }[] = [
  { value: undefined, label: 'All' },
  { value: 'pending', label: 'Pending' },
  { value: 'accepted', label: 'Accepted' },
  { value: 'declined', label: 'Declined' },
  { value: 'cancelled', label: 'Withdrawn' },
];

function OutboxList() {
  const [status, setStatus] = useState<RequestStatus | undefined>();
  const outbox = useOutboxQuery(status);

  const requests = outbox.data?.results ?? [];

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="pb-6">
        <h1 className="text-2xl font-light tracking-tight text-brand-950">
          My requests
        </h1>
        <p className="mt-1 text-sm text-brand-900/65">
          Requests you have sent to advocates and firms. Sending is always free.
        </p>
      </header>

      <div className="flex flex-wrap gap-2 pb-6">
        {FILTERS.map((filter) => (
          <Button
            key={filter.label}
            variant="ghost"
            size="sm"
            onClick={() => setStatus(filter.value)}
            className={cn(
              'border border-brand-800/10 text-brand-900/70',
              status === filter.value && 'bg-brand-800 text-brand-50'
            )}
          >
            {filter.label}
          </Button>
        ))}
      </div>

      {outbox.isLoading ? (
        <RequestListSkeleton />
      ) : requests.length === 0 ? (
        <RequestsEmpty
          title="No requests yet"
          description="When you contact an advocate or a firm, the request will appear here with their reply."
        />
      ) : (
        <div className="space-y-4">
          {requests.map((request) => (
            <Card
              key={request.id}
              className="border-brand-800/10 transition-shadow duration-200 hover:shadow-md"
            >
              <CardContent className="p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="truncate text-base font-medium text-brand-950">
                        {request.title}
                      </h2>
                      <RequestStatusBadge
                        status={request.status}
                        label={request.status_display}
                      />
                    </div>
                    <p className="mt-1 text-sm text-brand-900/65">
                      To{' '}
                      <Link
                        to={`/${request.target.type === 'lawyer' ? 'lawyers' : 'firms'}/${request.target.id}`}
                        className="font-medium text-brand-900 underline-offset-2 hover:underline"
                      >
                        {request.target.name}
                      </Link>{' '}
                      · {request.practice_area} ·{' '}
                      {formatRequestDate(request.created_at)}
                    </p>
                  </div>

                  <Button asChild variant="ghost" size="sm">
                    <Link to={`/marketplace/requests/${request.id}`}>
                      View
                      <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
                    </Link>
                  </Button>
                </div>

                <p className="mt-3 line-clamp-2 text-sm text-brand-900/70">
                  {request.description}
                </p>

                {/*
                  Acceptance opens a conversation in the same transaction, so
                  the thread id is present the moment the status flips.
                */}
                {request.status === 'accepted' && request.conversation_id && (
                  <Button asChild size="sm" className="mt-4">
                    <Link
                      to={`/marketplace/conversations/${request.conversation_id}`}
                    >
                      <MessageSquare className="mr-1.5 h-3.5 w-3.5" />
                      Open conversation
                    </Link>
                  </Button>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export default function MyRequestsPage() {
  return (
    <div className="min-h-screen bg-brand-50/40">
      <RequireAuth
        title="Sign in to see your requests"
        description="Your legal requests are private to you and the professional you contacted."
      >
        <OutboxList />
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
/**
 * Client-only: the requests this account sent.
 *
 * A professional account has no outgoing requests and writes no reviews, so
 * this surface is not theirs — they are sent to their own dashboard rather
 * than shown an empty version of somebody else's page.
 */
export const middleware = [requireClient];
