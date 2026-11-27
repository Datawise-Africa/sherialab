/**
 * `/marketplace/inbox` — the professional's request queue (spec §45, §46).
 *
 * One inbox covers both hats: a user who practises individually *and*
 * administers a firm sees both streams here, with `target_type` saying which
 * applies to each row. That is why this is not `/dashboard/lawyer/requests` —
 * there is one queue, not one per role.
 *
 * A firm's requests are answerable by firm administrators only; an associate
 * gets an empty list rather than a 403, so "empty" is a legitimate state and
 * not necessarily an error.
 */

import { useState } from 'react';
import { Link } from 'react-router';
import { Loader2, Lock, MessageSquare, Phone } from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Textarea } from '~/components/ui/textarea';
import {
  useAcceptRequestMutation,
  useDeclineRequestMutation,
  useInboxQuery,
} from '~/features/marketplace';
import type { InboxLegalRequest, RequestStatus } from '~/lib/types/marketplace';
import { requireProfessional } from '~/lib/auth/middleware.server';
import { generateSEOTags } from '~/lib/utils/seo';
import type { Route } from './+types/inbox';
import { cn } from '~/lib/utils';

import {
  formatRequestDate,
  RequestListSkeleton,
  RequestsEmpty,
  RequestStatusBadge,
  RequireAuth,
  RequireProfessional,
} from './_components/request-shell';

/**
 * Server-side gate (auth spike). With the session in a cookie the answer is
 * known before this route renders, so a signed-out visitor is redirected
 * rather than shown the page and bounced afterwards. The in-page
 * `RequireProfessional` stays for now as the client-navigation path.
 */
export const middleware: Route.MiddlewareFunction[] = [requireProfessional];

export function meta() {
  return generateSEOTags({
    title: 'Client Requests',
    description:
      'Review and respond to client legal requests sent to you on Sheria Lab.',
    url: '/marketplace/inbox',
  });
}

const FILTERS: { value?: RequestStatus; label: string }[] = [
  { value: undefined, label: 'All' },
  { value: 'pending', label: 'Awaiting reply' },
  { value: 'accepted', label: 'Accepted' },
  { value: 'declined', label: 'Declined' },
];

function InboxCard({ request }: Readonly<{ request: InboxLegalRequest }>) {
  const accept = useAcceptRequestMutation();
  const decline = useDeclineRequestMutation();
  const [note, setNote] = useState('');
  const [mode, setMode] = useState<'accept' | 'decline' | null>(null);

  const isPending = accept.isPending || decline.isPending;
  const error = accept.error ?? decline.error;

  const submit = () => {
    const payload = { id: request.id, note: note.trim() || undefined };
    if (mode === 'accept') accept.mutate(payload);
    if (mode === 'decline') decline.mutate(payload);
  };

  return (
    <Card className="border-brand-800/10">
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
              {request.target_type === 'firm' && (
                <Badge variant="outline" className="text-xs">
                  Firm
                </Badge>
              )}
            </div>
            <p className="mt-1 text-sm text-brand-900/65">
              {request.client_name} · {request.practice_area} ·{' '}
              {formatRequestDate(request.created_at)}
            </p>
          </div>
        </div>

        <p className="mt-3 text-sm leading-relaxed whitespace-pre-wrap text-brand-900/80">
          {request.description}
        </p>

        <div className="mt-4 flex flex-wrap gap-4 text-sm text-brand-900/65">
          {(request.city || request.county) && (
            <span>
              {[request.city, request.county].filter(Boolean).join(', ')}
            </span>
          )}
          {request.remote_requested && <span>Open to remote consultation</span>}
        </div>

        {/*
          The phone number is withheld until acceptance so a professional
          cannot harvest numbers by never replying. Show the lock, not a blank
          field that reads as a bug.
        */}
        <div className="mt-4 flex items-center gap-2 rounded-lg border border-brand-800/10 bg-brand-50/60 px-3 py-2 text-sm">
          {request.contact_phone ? (
            <>
              <Phone className="h-3.5 w-3.5 text-brand-900/65" aria-hidden />
              <span className="text-brand-950">{request.contact_phone}</span>
            </>
          ) : (
            <>
              <Lock className="h-3.5 w-3.5 text-brand-900/65" aria-hidden />
              <span className="text-brand-900/65">
                Phone number is released when you accept
              </span>
            </>
          )}
        </div>

        {error && (
          <Alert variant="destructive" className="mt-4">
            <AlertDescription>{error.message}</AlertDescription>
          </Alert>
        )}

        {request.status === 'accepted' && request.conversation_id && (
          <Button asChild size="sm" className="mt-4">
            <Link to={`/marketplace/conversations/${request.conversation_id}`}>
              <MessageSquare className="mr-1.5 h-3.5 w-3.5" />
              Open conversation
            </Link>
          </Button>
        )}

        {request.can_respond && (
          <div className="mt-4 border-t border-brand-800/10 pt-4">
            {mode ? (
              <div className="space-y-3">
                <Textarea
                  value={note}
                  onChange={(event) => setNote(event.target.value)}
                  rows={3}
                  placeholder={
                    mode === 'accept'
                      ? 'Optional note to the client — when you are free, what you need from them.'
                      : 'Optional note — a brief reason helps the client find someone else faster.'
                  }
                />
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" disabled={isPending} onClick={submit}>
                    {isPending && (
                      <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
                    )}
                    {mode === 'accept' ? 'Accept request' : 'Decline request'}
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={isPending}
                    onClick={() => setMode(null)}
                  >
                    Back
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex flex-wrap gap-2">
                <Button size="sm" onClick={() => setMode('accept')}>
                  Accept
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setMode('decline')}
                >
                  Decline
                </Button>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function InboxList() {
  const [status, setStatus] = useState<RequestStatus | undefined>();
  const inbox = useInboxQuery(status);

  const requests = inbox.data?.results ?? [];
  // `pending_count` ignores the active filter, so the badge stays truthful
  // while the list is narrowed.
  const pendingCount = inbox.data?.pending_count ?? 0;

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="pb-6">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-light tracking-tight text-brand-950">
            Client requests
          </h1>
          {pendingCount > 0 && (
            <Badge className="bg-amber-100 text-amber-900">
              {pendingCount} awaiting reply
            </Badge>
          )}
        </div>
        <p className="mt-1 text-sm text-brand-900/65">
          Matters sent to you by clients. Accepting opens a private
          conversation.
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

      {inbox.isLoading ? (
        <RequestListSkeleton />
      ) : requests.length === 0 ? (
        <RequestsEmpty
          title="Nothing here yet"
          description="Client requests sent to you will appear here. If you practise at a firm, only firm administrators see the firm's requests."
        />
      ) : (
        <div className="space-y-4">
          {requests.map((request) => (
            <InboxCard key={request.id} request={request} />
          ))}
        </div>
      )}
    </div>
  );
}

export default function RequestInboxPage() {
  return (
    <div className="min-h-screen bg-brand-50/40">
      <RequireAuth
        title="Sign in to see your client requests"
        description="Requests are private to you and the client who sent them."
      >
        <RequireProfessional
          title="This is an advocate's inbox"
          description="Client requests arrive here once you have an approved advocate or firm profile."
        >
          <InboxList />
        </RequireProfessional>
      </RequireAuth>
    </div>
  );
}
