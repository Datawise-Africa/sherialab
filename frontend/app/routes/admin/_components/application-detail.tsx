/**
 * One application, laid out as a verification checklist.
 *
 * A firm is not one credential but several — its KRA PIN plus a practising
 * number for every advocate it lists — and each is checked the same way an
 * individual advocate's is. The numbers are therefore the most prominent thing
 * on the panel, in a monospace column that can be read against the LSK roll
 * without hunting through prose.
 *
 * `credential_conflicts` comes from the server and is advisory: an advocate
 * may legitimately hold their own listing *and* appear on their firm's roster,
 * so a conflict is shown loudly and blocks nothing.
 */

import { useState } from 'react';
import {
  Building2,
  CheckCircle2,
  CircleAlert,
  Loader2,
  Mail,
  MapPin,
  Phone,
  Scale,
  TriangleAlert,
  XCircle,
} from 'lucide-react';
import { toastUtils } from '~/lib/utils/toast';

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '~/components/ui/alert-dialog';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Textarea } from '~/components/ui/textarea';
import {
  useApplicationDecisionMutation,
  useApplicationDetailQuery,
} from '~/features/marketplace';
import { getApiErrorMessage } from '~/lib/api/errors';
import type { ApplicationDetail } from '~/lib/types/marketplace';

type Props = Readonly<{
  applicationId: string;
  onDecided: () => void;
}>;

export function ApplicationDetailPanel({ applicationId, onDecided }: Props) {
  const { data, isPending } = useApplicationDetailQuery(applicationId);
  const decide = useApplicationDecisionMutation();
  const [notes, setNotes] = useState('');

  if (isPending || !data) {
    return (
      <Card className="border-brand-800/10">
        <CardContent className="flex items-center gap-2 p-10 text-sm text-brand-900/65">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          Loading application…
        </CardContent>
      </Card>
    );
  }

  const settled = data.status === 'approved' || data.status === 'rejected';

  const submit = async (action: 'approve' | 'reject') => {
    if (action === 'reject' && !notes.trim()) {
      toastUtils.error(
        'Add a reason first',
        'The applicant is emailed this text.'
      );
      return;
    }
    try {
      await decide.mutateAsync({ id: data.id, action, notes: notes.trim() });
      toastUtils.success(
        action === 'approve' ? 'Application approved' : 'Application rejected',
        action === 'approve'
          ? 'They have been emailed a link to set their password.'
          : 'The applicant has been emailed your reason.'
      );
      setNotes('');
      onDecided();
    } catch (error) {
      toastUtils.error(
        'That decision did not go through',
        getApiErrorMessage(error)
      );
    }
  };

  return (
    <Card className="border-brand-800/10">
      <CardContent className="space-y-6 p-6">
        <Header data={data} />

        {data.credential_conflicts.length > 0 ? (
          <div
            role="alert"
            className="rounded-lg border border-amber-300 bg-amber-50 p-4"
          >
            <p className="flex items-center gap-2 text-sm font-semibold text-amber-900">
              <TriangleAlert className="h-4 w-4" aria-hidden />
              Already on the platform
            </p>
            <ul className="mt-2 space-y-1 text-sm text-amber-900/85">
              {data.credential_conflicts.map((conflict) => (
                <li key={conflict}>• {conflict}</li>
              ))}
            </ul>
            <p className="mt-2 text-xs text-amber-900/70">
              This does not block approval — an advocate may hold their own
              listing and also appear on a firm’s roster. Check before deciding.
            </p>
          </div>
        ) : null}

        <VerificationChecklist data={data} />

        <Contact data={data} />

        {settled ? (
          <SettledNotice data={data} />
        ) : (
          <div className="space-y-3 border-t border-brand-800/10 pt-5">
            <label
              htmlFor="review-notes"
              className="block text-sm font-medium text-brand-900"
            >
              Notes
              <span className="ml-1.5 font-normal text-brand-900/65">
                — required to reject; the applicant is emailed this text
              </span>
            </label>
            <Textarea
              id="review-notes"
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              placeholder="e.g. This practising number does not appear on the LSK roll."
              rows={3}
              disabled={decide.isPending}
            />
            <div className="flex flex-wrap gap-3">
              {/* Approving creates a real account and publishes a public
                  profile off one click, and there is no undo — so it asks
                  first, and names what it is about to do. */}
              <AlertDialog>
                <AlertDialogTrigger asChild>
                  <Button disabled={decide.isPending} className="flex-1">
                    {decide.isPending ? (
                      <Loader2
                        className="mr-2 h-4 w-4 animate-spin"
                        aria-hidden
                      />
                    ) : (
                      <CheckCircle2 className="mr-2 h-4 w-4" aria-hidden />
                    )}
                    Approve &amp; create account
                  </Button>
                </AlertDialogTrigger>
                <AlertDialogContent>
                  <AlertDialogHeader>
                    <AlertDialogTitle>
                      Approve{' '}
                      {data.full_name || data.firm_name || 'this applicant'}?
                    </AlertDialogTitle>
                    <AlertDialogDescription>
                      This creates their account, emails a single-use link to
                      set a password, and publishes their profile to the public
                      marketplace. There is no undo — a published profile can
                      only be suspended afterwards.
                    </AlertDialogDescription>
                  </AlertDialogHeader>
                  <AlertDialogFooter>
                    <AlertDialogCancel>Keep reviewing</AlertDialogCancel>
                    <AlertDialogAction onClick={() => submit('approve')}>
                      Approve and publish
                    </AlertDialogAction>
                  </AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>
              <Button
                variant="outline"
                onClick={() => submit('reject')}
                disabled={decide.isPending}
                className="flex-1 border-destructive/30 text-destructive hover:bg-destructive/5"
              >
                <XCircle className="mr-2 h-4 w-4" aria-hidden />
                Reject
              </Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function Header({ data }: Readonly<{ data: ApplicationDetail }>) {
  const Icon = data.applicant_type === 'firm' ? Building2 : Scale;
  return (
    <header className="flex items-start gap-3">
      <span className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-100">
        <Icon className="h-5 w-5 text-brand-700" aria-hidden />
      </span>
      <div className="min-w-0">
        <h2 className="truncate text-lg font-semibold text-brand-950">
          {data.applicant_type === 'firm' ? data.firm_name : data.full_name}
        </h2>
        <p className="text-sm text-brand-900/65">
          {data.applicant_type === 'firm' ? 'Law firm' : 'Advocate'} · reference{' '}
          <span className="font-mono">{data.id}</span>
        </p>
      </div>
    </header>
  );
}

/**
 * The numbers to check, numbered as one continuous list.
 *
 * A firm is `1 + n` checks, not two categories — a reviewer working a single
 * numbered list finishes it in a way that "here is a firm, here are some
 * lawyers" does not.
 */
function VerificationChecklist({
  data,
}: Readonly<{ data: ApplicationDetail }>) {
  const isFirm = data.applicant_type === 'firm';

  return (
    <section>
      <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-brand-900">
        <CircleAlert className="h-4 w-4" aria-hidden />
        Verify on the LSK roll
      </h3>

      <ol className="space-y-2">
        <ChecklistItem
          index={1}
          title={isFirm ? 'Firm KRA PIN' : 'Practising number'}
          credential={isFirm ? data.kra_pin : data.practising_number}
          subtitle={
            isFirm
              ? `Registered as: ${data.firm_name}`
              : `Registered as: ${data.full_name}`
          }
        />

        {isFirm
          ? data.roster.map((entry, position) => (
              <ChecklistItem
                key={entry.id}
                index={position + 2}
                title={entry.full_name}
                credential={entry.practising_number}
                subtitle={
                  [entry.practice_areas.join(', '), entry.focus]
                    .filter(Boolean)
                    .join(' · ') || undefined
                }
              />
            ))
          : null}
      </ol>

      {isFirm && data.roster.length === 0 ? (
        <p className="mt-2 text-sm text-brand-900/65">
          The firm listed no advocates.
        </p>
      ) : null}
    </section>
  );
}

function ChecklistItem({
  index,
  title,
  credential,
  subtitle,
}: Readonly<{
  index: number;
  title: string;
  credential: string;
  subtitle?: string;
}>) {
  return (
    <li className="flex items-start gap-3 rounded-lg border border-brand-800/10 bg-white/60 p-3">
      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-brand-100 text-[11px] font-semibold text-brand-800">
        {index}
      </span>
      <div className="min-w-0 flex-1">
        <p className="font-medium text-brand-950">{title}</p>
        {subtitle ? (
          <p className="truncate text-xs text-brand-900/65">{subtitle}</p>
        ) : null}
      </div>
      <code className="shrink-0 rounded bg-brand-50 px-2 py-1 font-mono text-sm text-brand-900">
        {credential || '—'}
      </code>
    </li>
  );
}

function Contact({ data }: Readonly<{ data: ApplicationDetail }>) {
  const location = [data.city, data.county].filter(Boolean).join(', ');
  return (
    <section className="grid gap-2 border-t border-brand-800/10 pt-5 text-sm text-brand-900/70">
      <p className="flex items-center gap-2">
        <Mail className="h-4 w-4 text-brand-900/65" aria-hidden />
        {data.contact_email}
      </p>
      {data.contact_phone ? (
        <p className="flex items-center gap-2">
          <Phone className="h-4 w-4 text-brand-900/65" aria-hidden />
          {data.contact_phone}
        </p>
      ) : null}
      {location ? (
        <p className="flex items-center gap-2">
          <MapPin className="h-4 w-4 text-brand-900/65" aria-hidden />
          {location}
        </p>
      ) : null}
      {data.practice_areas.length > 0 ? (
        <p className="text-brand-900/65">
          Practice areas: {data.practice_areas.join(', ')}
        </p>
      ) : null}
    </section>
  );
}

function SettledNotice({ data }: Readonly<{ data: ApplicationDetail }>) {
  const approved = data.status === 'approved';
  return (
    <div className="border-t border-brand-800/10 pt-5">
      <p className="flex items-center gap-2 text-sm font-medium text-brand-900">
        {approved ? (
          <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden />
        ) : (
          <XCircle className="h-4 w-4 text-destructive" aria-hidden />
        )}
        {approved ? 'Approved' : 'Rejected'}
        {data.reviewed_by_email ? ` by ${data.reviewed_by_email}` : ''}
      </p>
      {data.review_notes ? (
        <p className="mt-2 rounded-lg bg-brand-50 p-3 text-sm text-brand-900/70">
          {data.review_notes}
        </p>
      ) : null}
    </div>
  );
}
