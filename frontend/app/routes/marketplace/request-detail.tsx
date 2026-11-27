/**
 * `/marketplace/requests/:id` — one request, as the client who sent it.
 *
 * The backend answers 404 (not 403) for a request that isn't yours, so an
 * unauthorised id and a deleted one are indistinguishable here by design —
 * confirming that an id names a real matter would leak that a matter exists.
 * The not-found copy is written to cover both without guessing.
 */

import { useState } from 'react';
import { Link, useParams } from 'react-router';
import { ArrowLeft, Loader2, MessageSquare } from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import {
  useCancelRequestMutation,
  useLegalRequestQuery,
} from '~/features/marketplace';
import type { ClientLegalRequest } from '~/lib/types/marketplace';
import { generateSEOTags } from '~/lib/utils/seo';

import {
  ProfileNotFound,
  ProfileSkeleton,
  Section,
} from './_components/profile-shell';
import {
  formatRequestDate,
  RequestStatusBadge,
  RequireAuth,
} from './_components/request-shell';
import { requireClient } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'Legal Request',
    description: 'View the status and details of a legal request you sent.',
  });
}

/** The client view is the one with a `target`; the inbox view has `target_type`. */
const isClientView = (request: unknown): request is ClientLegalRequest =>
  typeof request === 'object' && request !== null && 'target' in request;

function RequestDetail({ id }: Readonly<{ id: string }>) {
  const requestQuery = useLegalRequestQuery(id);
  const cancelRequest = useCancelRequestMutation();
  const [confirmingCancel, setConfirmingCancel] = useState(false);

  if (requestQuery.isLoading) return <ProfileSkeleton />;
  if (requestQuery.isError || !requestQuery.data) {
    return (
      <ProfileNotFound
        title="Request not found"
        description="This request is not available. It may have been withdrawn, or the link may be out of date."
      />
    );
  }

  const request = requestQuery.data;

  // Guards the client-only fields below; the same id read by the professional
  // returns a different shape.
  if (!isClientView(request)) {
    return (
      <ProfileNotFound
        title="Request not found"
        description="This request is not available from here."
      />
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6 lg:px-8">
      <Link
        to="/marketplace/requests"
        className="inline-flex items-center gap-1.5 text-sm text-brand-900/65 transition-colors duration-200 hover:text-brand-950"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        All requests
      </Link>

      <header className="pt-4 pb-6">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-light tracking-tight text-brand-950">
            {request.title}
          </h1>
          <RequestStatusBadge
            status={request.status}
            label={request.status_display}
          />
        </div>
        <p className="mt-2 text-sm text-brand-900/65">
          Sent to{' '}
          <Link
            to={`/${request.target.type === 'lawyer' ? 'lawyers' : 'firms'}/${request.target.id}`}
            className="font-medium text-brand-900 underline-offset-2 hover:underline"
          >
            {request.target.name}
          </Link>{' '}
          on {formatRequestDate(request.created_at)}
        </p>
      </header>

      {request.status === 'accepted' && request.conversation_id && (
        <Card className="mb-6 border-emerald-200 bg-emerald-50/60">
          <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
            <div>
              <p className="text-sm font-medium text-emerald-900">
                {request.target.name} accepted your request
              </p>
              {request.response_note && (
                <p className="mt-1 text-sm text-emerald-900/75">
                  “{request.response_note}”
                </p>
              )}
            </div>
            <Button asChild size="sm">
              <Link
                to={`/marketplace/conversations/${request.conversation_id}`}
              >
                <MessageSquare className="mr-1.5 h-3.5 w-3.5" />
                Open conversation
              </Link>
            </Button>
          </CardContent>
        </Card>
      )}

      {request.status === 'declined' && (
        <Card className="mb-6 border-rose-200 bg-rose-50/60">
          <CardContent className="p-5">
            <p className="text-sm font-medium text-rose-900">
              {request.target.name} passed on this matter
            </p>
            {request.response_note && (
              <p className="mt-1 text-sm text-rose-900/75">
                “{request.response_note}”
              </p>
            )}
            <p className="mt-2 text-sm text-rose-900/70">
              You can send the same matter to another advocate or firm — there
              is no limit and no charge.
            </p>
            <Button asChild variant="outline" size="sm" className="mt-3">
              <Link to="/find-legal-help">Find someone else</Link>
            </Button>
          </CardContent>
        </Card>
      )}

      <div className="space-y-6">
        <Section title="What you described">
          <p className="text-sm leading-relaxed whitespace-pre-wrap text-brand-900/80">
            {request.description}
          </p>
        </Section>

        <Section title="Details">
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-brand-900/65">Area of law</dt>
              <dd className="text-brand-950">{request.practice_area}</dd>
            </div>
            {request.specialization && (
              <div>
                <dt className="text-brand-900/65">Specialization</dt>
                <dd className="text-brand-950">{request.specialization}</dd>
              </div>
            )}
            {(request.city || request.county) && (
              <div>
                <dt className="text-brand-900/65">Location</dt>
                <dd className="text-brand-950">
                  {[request.city, request.county].filter(Boolean).join(', ')}
                </dd>
              </div>
            )}
            <div>
              <dt className="text-brand-900/65">Remote consultation</dt>
              <dd className="text-brand-950">
                {request.remote_requested ? 'Requested' : 'Not requested'}
              </dd>
            </div>
          </dl>
        </Section>

        {request.can_cancel && (
          <Section title="Withdraw">
            <p className="text-sm text-brand-900/70">
              Withdrawing removes this from {request.target.name}&apos;s inbox.
              You can always send a new request later.
            </p>

            {cancelRequest.isError && (
              <Alert variant="destructive" className="mt-3">
                <AlertDescription>
                  {cancelRequest.error.message}
                </AlertDescription>
              </Alert>
            )}

            {confirmingCancel ? (
              <div className="mt-3 flex flex-wrap gap-2">
                <Button
                  variant="destructive"
                  size="sm"
                  disabled={cancelRequest.isPending}
                  onClick={() => cancelRequest.mutate(request.id)}
                >
                  {cancelRequest.isPending && (
                    <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
                  )}
                  Yes, withdraw it
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setConfirmingCancel(false)}
                >
                  Keep it
                </Button>
              </div>
            ) : (
              <Button
                variant="outline"
                size="sm"
                className="mt-3"
                onClick={() => setConfirmingCancel(true)}
              >
                Withdraw request
              </Button>
            )}
          </Section>
        )}
      </div>
    </div>
  );
}

export default function RequestDetailPage() {
  const { id } = useParams();

  return (
    <div className="min-h-screen bg-brand-50/40">
      <RequireAuth
        title="Sign in to view this request"
        description="Legal requests are private to you and the professional you contacted."
      >
        {id ? <RequestDetail id={id} /> : null}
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
 * Client-only: one of those requests.
 *
 * A professional account has no outgoing requests and writes no reviews, so
 * this surface is not theirs — they are sent to their own dashboard rather
 * than shown an empty version of somebody else's page.
 */
export const middleware = [requireClient];
