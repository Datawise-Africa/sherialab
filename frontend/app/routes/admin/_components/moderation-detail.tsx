/**
 * One profile under review, with the decision form and full audit trail.
 *
 * Two rules the form enforces rather than discovers:
 *
 * - **Notes are required for `rejected` and `info_requested`**, because that
 *   text is what the professional is shown. The server refuses without it.
 * - **Only decisions valid from the current status are offered.** Approving an
 *   already-approved profile is a 400 an administrator can do nothing with.
 *
 * `info_requested` is deliberately given equal weight to rejection: it reopens
 * the profile for editing instead of refusing it, and is usually the right call
 * when something is merely missing.
 */

import { useState } from 'react';
import {
  CircleAlert,
  Download,
  FileText,
  History,
  Loader2,
} from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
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
import { Badge } from '~/components/ui/badge';
import { toastUtils } from '~/lib/utils/toast';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Label } from '~/components/ui/label';
import { Textarea } from '~/components/ui/textarea';
import {
  ACTION_LABELS,
  availableActions,
  conversationService,
  useModerationDecisionMutation,
  useModerationDetailQuery,
  type ModerationKind,
} from '~/features/marketplace';
import type {
  ModerationAction,
  VerificationDocument,
} from '~/lib/types/marketplace';
import { formatDateTime } from '~/lib/utils/date';
import { cn } from '~/lib/utils';

/**
 * Documents live on private storage and re-check authorisation per request, so
 * this fetches with the auth header rather than linking straight at the URL.
 */
function DocumentRow({
  document,
}: Readonly<{ document: VerificationDocument }>) {
  const [isDownloading, setIsDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const download = async () => {
    setIsDownloading(true);
    setError(null);
    try {
      const blob = await conversationService.downloadAttachment(
        document.download_url
      );
      const objectUrl = URL.createObjectURL(blob);
      const anchor = globalThis.document.createElement('a');
      anchor.href = objectUrl;
      anchor.download = document.original_filename || 'document';
      anchor.click();
      URL.revokeObjectURL(objectUrl);
    } catch {
      setError('That document could not be downloaded.');
    } finally {
      setIsDownloading(false);
    }
  };

  return (
    <li className="flex items-center justify-between gap-3 rounded-lg border border-brand-800/10 bg-white p-3">
      <div className="flex min-w-0 items-center gap-2">
        <FileText className="h-4 w-4 shrink-0 text-brand-900/65" aria-hidden />
        <div className="min-w-0">
          <p className="truncate text-sm text-brand-950">
            {document.document_type_name}
          </p>
          <p className="truncate text-xs text-brand-900/65">
            {document.original_filename} ·{' '}
            {Math.max(1, Math.round(document.size_bytes / 1024))} KB
          </p>
          {error && <p className="text-xs text-rose-600">{error}</p>}
        </div>
      </div>
      <Button
        variant="ghost"
        size="sm"
        onClick={download}
        disabled={isDownloading}
      >
        {isDownloading ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
        ) : (
          <Download className="h-3.5 w-3.5" />
        )}
      </Button>
    </li>
  );
}

/** One credential to check, numbered so a reviewer can work down the list. */
function CredentialRow({
  index,
  title,
  credential,
  subtitle,
}: Readonly<{
  index: number;
  title: string;
  credential?: string;
  subtitle?: string;
}>) {
  return (
    <li className="flex items-start gap-3 rounded-lg border border-brand-800/10 p-3">
      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-brand-100 text-xs font-medium text-brand-800">
        {index}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium text-brand-950">{title}</p>
        {subtitle && (
          <p className="mt-0.5 text-xs text-brand-900/65">{subtitle}</p>
        )}
      </div>
      {/* Monospace because this is a string to compare character by character
          against a register, not prose. */}
      <span className="shrink-0 font-mono text-sm text-brand-950">
        {credential || '—'}
      </span>
    </li>
  );
}

/** Publishing a profile and taking a live one down both ask first. */
const needsConfirmation = (action: ModerationAction) =>
  action === 'approved' || action === 'suspended';

export function ModerationDetailPanel({
  kind,
  id,
  onDecided,
}: Readonly<{
  kind: ModerationKind;
  id: string;
  /**
   * Closes the pane after a decision. Without it the profile leaves the queue
   * but stays open here, its Decision card now reading "No decisions are
   * available from this status." — a dead control where the action was (Y5).
   */
  onDecided?: () => void;
}>) {
  const detail = useModerationDetailQuery(kind, id);
  const decide = useModerationDecisionMutation(kind, id);
  const [notes, setNotes] = useState('');

  if (detail.isLoading) {
    return (
      <Card className="border-brand-800/10">
        <CardContent className="p-8 text-center">
          <Loader2 className="mx-auto h-5 w-5 animate-spin text-brand-900/65" />
        </CardContent>
      </Card>
    );
  }

  if (detail.isError || !detail.data) {
    return (
      <Alert variant="destructive">
        <AlertDescription>That profile could not be loaded.</AlertDescription>
      </Alert>
    );
  }

  const profile = detail.data;
  const profileName = profile.public_name || profile.name || 'this profile';
  const actions = availableActions(profile.status);

  const submit = (action: ModerationAction) => {
    if (ACTION_LABELS[action].requiresNotes && !notes.trim()) {
      // A refusal the applicant cannot read is not a decision, it is a wall.
      toastUtils.error(
        'Add a reason first',
        'The applicant is emailed this text.'
      );
      return;
    }
    decide.mutate(
      { action, notes: notes.trim() },
      {
        onSuccess: () => {
          toastUtils.success(
            `${ACTION_LABELS[action].label} recorded`,
            ACTION_LABELS[action].description
          );
          setNotes('');
          onDecided?.();
        },
      }
    );
  };

  return (
    <div className="space-y-4">
      <Card className="border-brand-800/10">
        <CardContent className="p-5">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-medium text-brand-950">
              {profileName}
            </h2>
            <Badge variant="outline">{profile.status.replace(/_/g, ' ')}</Badge>
            {profile.is_public && (
              <Badge className="bg-emerald-100 text-emerald-800">Live</Badge>
            )}
          </div>

          <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-brand-900/65">Submitted</dt>
              <dd className="text-brand-950">
                {formatDateTime(profile.submitted_at)}
              </dd>
            </div>
            <div>
              <dt className="text-brand-900/65">Last decision</dt>
              <dd className="text-brand-950">
                {formatDateTime(profile.reviewed_at)}
                {profile.reviewed_by_email && ` · ${profile.reviewed_by_email}`}
              </dd>
            </div>
          </dl>

          {/*
            The professional's own checklist. If anything is outstanding the
            profile should not be approved — it means the API would refuse to
            publish it anyway.
          */}
          {profile.submission_errors.length > 0 && (
            <Alert className="mt-4">
              <AlertDescription>
                <span className="font-medium">Incomplete profile.</span> The
                applicant still has outstanding items:{' '}
                {profile.submission_errors.join(' ')}
              </AlertDescription>
            </Alert>
          )}

          {profile.review_notes && (
            <div className="mt-4 rounded-lg bg-brand-900/5 p-3">
              <p className="text-xs text-brand-900/65">Previous notes</p>
              <p className="mt-0.5 text-sm text-brand-900/80">
                {profile.review_notes}
              </p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* The same evidence the Applications queue puts in front of a
          reviewer. Without it this pane showed a name, a status and "No
          documents uploaded", and still asked for approve or reject — a
          decision with nothing to check it against (PS3). */}
      <Card className="border-brand-800/10">
        <CardContent className="p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-medium text-brand-950">
            <CircleAlert className="h-4 w-4 text-brand-700" aria-hidden />
            Verify on the LSK roll
          </h3>

          <ol className="space-y-2">
            <CredentialRow
              index={1}
              title={kind === 'firms' ? 'Firm KRA PIN' : 'Practising number'}
              credential={
                kind === 'firms' ? profile.kra_pin : profile.practising_number
              }
              subtitle={`Registered as: ${profileName}`}
            />
            {(profile.roster ?? []).map((member, position) => (
              <CredentialRow
                key={member.id}
                index={position + 2}
                title={member.full_name}
                credential={member.practising_number}
                subtitle={
                  [member.practice_areas.join(', '), member.focus]
                    .filter(Boolean)
                    .join(' · ') || undefined
                }
              />
            ))}
          </ol>

          {(profile.email || profile.phone_number) && (
            <dl className="mt-4 grid gap-2 border-t border-brand-800/10 pt-4 text-sm sm:grid-cols-2">
              {profile.email && (
                <div>
                  <dt className="text-brand-900/65">Email</dt>
                  <dd className="text-brand-950">{profile.email}</dd>
                </div>
              )}
              {profile.phone_number && (
                <div>
                  <dt className="text-brand-900/65">Phone</dt>
                  <dd className="text-brand-950">{profile.phone_number}</dd>
                </div>
              )}
            </dl>
          )}
        </CardContent>
      </Card>

      <Card className="border-brand-800/10">
        <CardContent className="p-5">
          <h3 className="text-sm font-medium text-brand-950">
            Verification documents
          </h3>
          {profile.verification_documents.length === 0 ? (
            <p className="mt-2 text-sm text-brand-900/65">
              No documents uploaded.
            </p>
          ) : (
            <ul className="mt-3 space-y-2">
              {profile.verification_documents.map((document) => (
                <DocumentRow key={document.id} document={document} />
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <Card className="border-brand-800/10">
        <CardContent className="p-5">
          <h3 className="text-sm font-medium text-brand-950">Decision</h3>

          {actions.length === 0 ? (
            <p className="mt-2 text-sm text-brand-900/65">
              No decisions are available from this status.
            </p>
          ) : (
            <>
              {/* Same shape as the Applications queue: notes first, then the
                  decisions as buttons that act. This used to be a radio list
                  over a disabled "Record decision" — two interaction models for
                  the same job, on two screens one click apart (PS2). */}
              <div className="mt-3">
                <Label htmlFor="decision-notes">
                  Notes
                  <span className="ml-1.5 font-normal text-brand-900/65">
                    — required to reject or request more information; the
                    applicant is emailed this text
                  </span>
                </Label>
                <Textarea
                  id="decision-notes"
                  value={notes}
                  onChange={(event) => setNotes(event.target.value)}
                  rows={3}
                  placeholder="e.g. This practising number does not appear on the LSK roll."
                  disabled={decide.isPending}
                  className="mt-1.5"
                />
              </div>

              {decide.isError && (
                <Alert variant="destructive" className="mt-4">
                  <AlertDescription>{decide.error.message}</AlertDescription>
                </Alert>
              )}

              <div className="mt-4 flex flex-wrap gap-2">
                {actions.map((option) => {
                  const label = ACTION_LABELS[option];
                  const isPrimary =
                    option === 'approved' || option === 'reactivated';
                  const isDestructive =
                    option === 'rejected' || option === 'suspended';

                  const trigger = (
                    <Button
                      key={option}
                      variant={isPrimary ? 'default' : 'outline'}
                      disabled={decide.isPending}
                      onClick={
                        // Publishing and unpublishing ask first; the rest act.
                        needsConfirmation(option)
                          ? undefined
                          : () => submit(option)
                      }
                      className={cn(
                        isDestructive &&
                          'border-destructive/30 text-destructive hover:bg-destructive/5'
                      )}
                    >
                      {decide.isPending && (
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      )}
                      {label.label}
                    </Button>
                  );

                  if (!needsConfirmation(option)) return trigger;

                  return (
                    <AlertDialog key={option}>
                      <AlertDialogTrigger asChild>{trigger}</AlertDialogTrigger>
                      <AlertDialogContent>
                        <AlertDialogHeader>
                          <AlertDialogTitle>
                            {label.label} {profileName}?
                          </AlertDialogTitle>
                          <AlertDialogDescription>
                            {label.description}{' '}
                            {option === 'approved'
                              ? 'It becomes visible to everyone searching the marketplace.'
                              : 'Anyone holding a link to it will stop being able to see it.'}
                          </AlertDialogDescription>
                        </AlertDialogHeader>
                        <AlertDialogFooter>
                          <AlertDialogCancel>Keep reviewing</AlertDialogCancel>
                          <AlertDialogAction onClick={() => submit(option)}>
                            {label.label}
                          </AlertDialogAction>
                        </AlertDialogFooter>
                      </AlertDialogContent>
                    </AlertDialog>
                  );
                })}
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <Card className="border-brand-800/10">
        <CardContent className="p-5">
          <h3 className="flex items-center gap-1.5 text-sm font-medium text-brand-950">
            <History className="h-3.5 w-3.5 text-brand-900/65" aria-hidden />
            History
          </h3>

          {profile.audit_entries.length === 0 ? (
            <p className="mt-2 text-sm text-brand-900/65">
              No decisions recorded yet.
            </p>
          ) : (
            <ol className="mt-3 space-y-3">
              {/* Full history, not just the latest — approved → suspended →
                  reactivated should all be visible. */}
              {profile.audit_entries.map((entry) => (
                <li
                  key={entry.id}
                  className="border-l-2 border-brand-800/15 pl-3"
                >
                  <p className="text-sm text-brand-950">
                    {entry.action_display}
                  </p>
                  <p className="text-xs text-brand-900/65">
                    {entry.actor_email} · {formatDateTime(entry.created_at)}
                  </p>
                  {entry.notes && (
                    <p className="mt-1 text-sm text-brand-900/70">
                      {entry.notes}
                    </p>
                  )}
                </li>
              ))}
            </ol>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
