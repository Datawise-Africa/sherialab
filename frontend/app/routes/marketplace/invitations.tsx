/**
 * `/marketplace/invitations` — invite a past client to review you (spec §61).
 *
 * The screen has to be honest about two things that are easy to gloss over:
 *
 * 1. **Nothing is sent.** There is no email or SMS infrastructure behind this,
 *    so the professional copies the link and sends it themselves. The UI says
 *    so plainly rather than showing a "Send" button that only writes a row.
 * 2. **An invited review is checked before it appears.** It arrives pending,
 *    unlike a review earned through the platform. Someone expecting an instant
 *    five stars should learn that here, not from a support ticket.
 */

import { useState } from 'react';
import { Link } from 'react-router';
import { Check, Copy, Loader2, Send } from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Input } from '~/components/ui/input';
import { Label } from '~/components/ui/label';
import {
  useCreateInvitationMutation,
  useInvitationsQuery,
  useMyFirmsQuery,
  useRevokeInvitationMutation,
} from '~/features/marketplace';
import type {
  InvitationStatus,
  ReviewInvitation,
} from '~/lib/types/marketplace';
import { generateSEOTags } from '~/lib/utils/seo';
import { cn } from '~/lib/utils';

import {
  formatRequestDate,
  RequestListSkeleton,
  RequestsEmpty,
  RequireAuth,
  RequireProfessional,
} from './_components/request-shell';
import { requireProfessional } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'Invite Past Clients',
    description:
      'Invite clients you acted for before Sheria Lab to leave a review.',
    url: '/marketplace/invitations',
  });
}

const STATUS_STYLES: Record<InvitationStatus, string> = {
  pending: 'bg-amber-100 text-amber-900',
  accepted: 'bg-emerald-100 text-emerald-900',
  revoked: 'bg-slate-100 text-slate-700',
  expired: 'bg-slate-100 text-slate-700',
};

/** Clipboard access needs a user gesture and can still be refused. */
function CopyLinkButton({ url }: Readonly<{ url: string }>) {
  const [copied, setCopied] = useState(false);
  const [failed, setFailed] = useState(false);

  const copy = async () => {
    try {
      await globalThis.navigator.clipboard.writeText(url);
      setCopied(true);
      setFailed(false);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Denied permission or an insecure context — the link is on screen
      // anyway, so say so rather than failing silently.
      setFailed(true);
    }
  };

  return (
    <div>
      <Button variant="outline" size="sm" onClick={copy}>
        {copied ? (
          <Check className="mr-1.5 h-3.5 w-3.5 text-emerald-600" />
        ) : (
          <Copy className="mr-1.5 h-3.5 w-3.5" />
        )}
        {copied ? 'Copied' : 'Copy link'}
      </Button>
      {failed && (
        <p className="mt-1 text-xs text-brand-900/65">
          Copy failed — select the link above manually.
        </p>
      )}
    </div>
  );
}

function InvitationRow({
  invitation,
}: Readonly<{ invitation: ReviewInvitation }>) {
  const revoke = useRevokeInvitationMutation();

  return (
    <Card className="border-brand-800/10">
      <CardContent className="p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <p className="truncate text-sm font-medium text-brand-950">
                {invitation.client_name}
              </p>
              <Badge className={STATUS_STYLES[invitation.status]}>
                {invitation.status_display}
              </Badge>
            </div>
            <p className="mt-0.5 text-xs text-brand-900/65">
              {invitation.email || invitation.phone} · sent{' '}
              {formatRequestDate(invitation.created_at)}
              {invitation.is_redeemable &&
                ` · expires ${formatRequestDate(invitation.expires_at)}`}
            </p>
          </div>

          {invitation.is_redeemable && (
            <Button
              variant="ghost"
              size="sm"
              disabled={revoke.isPending}
              onClick={() => revoke.mutate(invitation.id)}
            >
              Withdraw
            </Button>
          )}
        </div>

        {invitation.invite_url && (
          <div className="mt-3 space-y-2 rounded-lg border border-brand-800/10 bg-brand-50/60 p-3">
            <p className="text-xs text-brand-900/65">
              Send this link to {invitation.client_name}:
            </p>
            <p className="break-all font-mono text-xs text-brand-950">
              {invitation.invite_url}
            </p>
            <CopyLinkButton url={invitation.invite_url} />
          </div>
        )}

        {invitation.status === 'accepted' && (
          <p className="mt-3 text-xs text-brand-900/65">
            Review submitted. It appears on your profile once our team has
            checked it.
          </p>
        )}

        {revoke.isError && (
          <Alert variant="destructive" className="mt-3">
            <AlertDescription>{revoke.error.message}</AlertDescription>
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}

function InvitationsView() {
  const myFirms = useMyFirmsQuery();
  const [firmId, setFirmId] = useState<string | undefined>();
  const invitations = useInvitationsQuery(firmId);
  const createInvitation = useCreateInvitationMutation();

  const [form, setForm] = useState({ client_name: '', email: '', phone: '' });

  const administered = (myFirms.data ?? []).filter((e) => e.is_firm_admin);
  const rows = invitations.data?.results ?? [];

  const submit = () => {
    createInvitation.mutate(
      {
        client_name: form.client_name.trim(),
        email: form.email.trim() || undefined,
        phone: form.phone.trim() || undefined,
        firm: firmId,
      },
      { onSuccess: () => setForm({ client_name: '', email: '', phone: '' }) }
    );
  };

  const canSubmit =
    form.client_name.trim().length >= 2 &&
    (form.email.trim() || form.phone.trim());

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="pb-6">
        <h1 className="text-2xl font-light tracking-tight text-brand-950">
          Invite past clients
        </h1>
        <p className="mt-1 text-sm text-brand-900/65">
          Worked with someone before Sheria Lab? Invite them to review you.
        </p>
      </header>

      {/* Inviting on behalf of a firm is a different act from inviting as
          yourself, so it is an explicit choice rather than a guess. */}
      {administered.length > 0 && (
        <div className="flex flex-wrap gap-2 pb-5">
          <Button
            size="sm"
            variant={!firmId ? 'default' : 'ghost'}
            className="border border-brand-800/10"
            onClick={() => setFirmId(undefined)}
          >
            As myself
          </Button>
          {administered.map((entry) => (
            <Button
              key={entry.firm.id}
              size="sm"
              variant={firmId === entry.firm.id ? 'default' : 'ghost'}
              className="border border-brand-800/10"
              onClick={() => setFirmId(entry.firm.id)}
            >
              As {entry.firm.name}
            </Button>
          ))}
        </div>
      )}

      <Card className="border-brand-800/10">
        <CardContent className="p-5">
          <h2 className="text-sm font-medium text-brand-950">New invitation</h2>

          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <Label htmlFor="client_name">Client name *</Label>
              <Input
                id="client_name"
                value={form.client_name}
                onChange={(e) =>
                  setForm({ ...form, client_name: e.target.value })
                }
                placeholder="Their name as it should appear on the review"
                className="mt-1.5"
              />
            </div>
            <div>
              <Label htmlFor="client_email">Email</Label>
              <Input
                id="client_email"
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="mt-1.5"
              />
            </div>
            <div>
              <Label htmlFor="client_phone">Phone</Label>
              <Input
                id="client_phone"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                placeholder="+254700000000"
                className="mt-1.5"
              />
            </div>
          </div>

          <p className="mt-2 text-xs text-brand-900/65">
            One of email or phone is needed so you can reach them.
          </p>

          {createInvitation.isError && (
            <Alert variant="destructive" className="mt-4">
              <AlertDescription>
                {createInvitation.error.message}
              </AlertDescription>
            </Alert>
          )}

          <Button
            className="mt-4"
            disabled={!canSubmit || createInvitation.isPending}
            onClick={submit}
          >
            {createInvitation.isPending ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <Send className="mr-2 h-4 w-4" />
            )}
            Create invitation link
          </Button>
        </CardContent>
      </Card>

      {/* Two expectations to set before they start, not after. */}
      <Alert className="mt-5">
        <AlertDescription>
          <span className="font-medium">You send the link yourself.</span> We
          don&apos;t email or text your client — create the invitation, copy the
          link, and send it however you normally reach them. Their review is
          checked by our team before it appears on your profile, and is labelled
          as an invited review.
        </AlertDescription>
      </Alert>

      <section className="pt-8">
        <h2 className="pb-3 text-sm font-medium tracking-wide text-brand-900/65 uppercase">
          Invitations sent
        </h2>

        {invitations.isLoading ? (
          <RequestListSkeleton />
        ) : invitations.isError ? (
          <Alert variant="destructive">
            <AlertDescription>
              You need an advocate profile, or firm administrator rights, to
              invite past clients.{' '}
              <Link to="/join-marketplace" className="underline">
                Join the marketplace
              </Link>
              .
            </AlertDescription>
          </Alert>
        ) : rows.length === 0 ? (
          <RequestsEmpty
            title="No invitations yet"
            description="Invitations you create appear here, with their link and whether the client has responded."
          />
        ) : (
          <div className={cn('space-y-3')}>
            {rows.map((invitation) => (
              <InvitationRow key={invitation.id} invitation={invitation} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

export default function InvitationsPage() {
  return (
    <div className="min-h-screen bg-brand-50/40">
      <RequireAuth
        title="Sign in to invite past clients"
        description="Only advocates and firm administrators can invite clients to review them."
      >
        <RequireProfessional
          title="Only advocates and firms can invite past clients"
          description="An invitation asks a former client to review your practice, so it needs an approved professional profile."
        >
          <InvitationsView />
        </RequireProfessional>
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
 *
 * `requireProfessional`, not `requireSession`: only an advocate or a firm
 * administrator can invite past clients, and a client used to get the whole
 * "Invite past clients" form with the explanation below the fold — a form they
 * could fill in and never submit (R2).
 */
export const middleware = [requireProfessional];
