/**
 * `/admin/reviews` — the reported-review queue (spec §91).
 *
 * The API and the moderation model were both already built; only this screen
 * was missing, so a defamation complaint from an advocate landed in a table
 * nobody could open. It is the highest-liability queue in the product: every
 * row is a published claim about a named professional, made by a named client.
 *
 * Master-detail like the other admin queues, and the same rule as those — with
 * nothing to select, the detail pane does not render.
 */

import { useState } from 'react';
import { AlertCircle, Flag, Loader2, Star } from 'lucide-react';

import { Alert, AlertDescription } from '~/components/ui/alert';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Textarea } from '~/components/ui/textarea';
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
import {
  reviewModerationLabels,
  useReviewModerationDetailQuery,
  useReviewModerationMutation,
  useReviewQueueQuery,
} from '~/features/marketplace';
import type {
  AdminReview,
  ReviewModerationAction,
  ReviewStatus,
} from '~/lib/types/marketplace';
import { formatDate } from '~/lib/utils/date';
import { generateSEOTags } from '~/lib/utils/seo';
import { toastUtils } from '~/lib/utils/toast';
import { cn } from '~/lib/utils';

export function meta() {
  return generateSEOTags({
    title: 'Reported Reviews',
    description:
      'Moderate reported reviews: decide whether a published claim about a professional stands.',
    url: '/admin/reviews',
  });
}

const filters: { label: string; statuses: ReviewStatus[] }[] = [
  { label: 'Reported', statuses: ['reported'] },
  { label: 'Published', statuses: ['published'] },
  { label: 'Hidden', statuses: ['hidden'] },
  { label: 'Removed', statuses: ['removed'] },
  { label: 'All', statuses: [] },
];

const statusStyles: Record<ReviewStatus, string> = {
  pending: 'bg-slate-100 text-slate-700',
  published: 'bg-emerald-100 text-emerald-900',
  reported: 'bg-amber-100 text-amber-900',
  hidden: 'bg-sky-100 text-sky-900',
  removed: 'bg-rose-100 text-rose-900',
};

export default function AdminReviewsPage() {
  const [filterIndex, setFilterIndex] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const statuses = filters[filterIndex].statuses;
  const queue = useReviewQueueQuery(
    // The API returns reported reviews unless asked otherwise, so "All" is the
    // one filter that has to say `all=true` — an empty status list means
    // "default", not "everything".
    statuses.length > 0
      ? statuses
      : ['published', 'reported', 'hidden', 'removed'],
    1
  );

  const rows = queue.data?.results ?? [];
  const hasQueue = queue.isLoading || rows.length > 0;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-brand-950">
          Reported reviews
        </h1>
        <p className="mt-1 text-sm text-brand-900/65">
          Every row is a published claim about a named advocate or firm. Oldest
          report first — the complaint that has waited longest is the one most
          owed an answer.
        </p>
      </header>

      <div className="flex flex-wrap items-center gap-2">
        {filters.map((filter, index) => (
          <Button
            key={filter.label}
            size="sm"
            variant="ghost"
            className={cn(
              'border border-brand-800/10 text-brand-900/75',
              filterIndex === index && 'bg-brand-800 text-brand-50'
            )}
            onClick={() => {
              setFilterIndex(index);
              setSelectedId(null);
            }}
          >
            {filter.label}
          </Button>
        ))}
      </div>

      {queue.isError && (
        <Alert className="border-red-200 bg-red-50 text-red-700">
          <AlertCircle className="h-4 w-4 text-red-500" />
          <AlertDescription>
            {queue.error instanceof Error
              ? queue.error.message
              : 'Failed to load the review queue.'}
          </AlertDescription>
        </Alert>
      )}

      <div className="flex flex-col gap-6 xl:flex-row">
        <div className={cn('w-full shrink-0', hasQueue && 'xl:w-[26rem]')}>
          {queue.isLoading ? (
            <div className="space-y-3">
              {[0, 1, 2].map((key) => (
                <div
                  key={key}
                  className="h-24 animate-pulse rounded-xl border border-brand-800/10 bg-white/60"
                />
              ))}
            </div>
          ) : rows.length === 0 ? (
            <Card className="border-brand-800/10">
              <CardContent className="p-8 text-center">
                <Flag
                  className="mx-auto h-7 w-7 text-brand-700/30"
                  aria-hidden
                />
                <p className="mt-3 text-sm font-medium text-brand-950">
                  Nothing in this queue
                </p>
                <p className="mt-1 text-sm text-brand-900/65">
                  {filterIndex === 0
                    ? 'No reviews are awaiting a decision.'
                    : 'No reviews match this filter.'}
                </p>
              </CardContent>
            </Card>
          ) : (
            <ul className="space-y-2">
              {rows.map((row) => (
                <li key={row.id}>
                  <QueueRow
                    row={row}
                    selected={selectedId === row.id}
                    onSelect={() => setSelectedId(row.id)}
                  />
                </li>
              ))}
            </ul>
          )}
        </div>

        {hasQueue && (
          <div className="min-w-0 flex-1">
            {selectedId ? (
              <ReviewDecisionPanel
                reviewId={selectedId}
                onDecided={() => setSelectedId(null)}
              />
            ) : (
              <Alert>
                <AlertDescription>
                  Select a review to read it in full, with who wrote it and what
                  was reported.
                </AlertDescription>
              </Alert>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function Stars({ rating }: Readonly<{ rating: number }>) {
  return (
    <span
      className="flex items-center gap-0.5"
      aria-label={`${rating} out of 5`}
    >
      {[1, 2, 3, 4, 5].map((star) => (
        <Star
          key={star}
          className={cn(
            'h-3.5 w-3.5',
            star <= rating ? 'fill-gold-400 text-gold-400' : 'text-brand-900/20'
          )}
          aria-hidden
        />
      ))}
    </span>
  );
}

function QueueRow({
  row,
  selected,
  onSelect,
}: Readonly<{
  row: AdminReview;
  selected: boolean;
  onSelect: () => void;
}>) {
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-current={selected ? 'true' : undefined}
      className={cn(
        'w-full rounded-xl border bg-white p-4 text-left transition-colors',
        selected
          ? 'border-brand-700 ring-1 ring-brand-700/20'
          : 'border-brand-800/10 hover:border-brand-800/25'
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-brand-950">
            {row.professional.name}
          </p>
          <p className="mt-0.5 truncate text-xs text-brand-900/65">
            by {row.author}
          </p>
        </div>
        <Badge
          variant="secondary"
          className={cn('shrink-0 border-0', statusStyles[row.status])}
        >
          {row.status}
        </Badge>
      </div>

      <div className="mt-2 flex items-center gap-3">
        <Stars rating={row.rating} />
        {row.open_report_count > 0 && (
          <span className="flex items-center gap-1 text-xs font-medium text-amber-800">
            <Flag className="h-3 w-3" aria-hidden />
            {row.open_report_count} open{' '}
            {row.open_report_count === 1 ? 'report' : 'reports'}
          </span>
        )}
      </div>

      <p className="mt-2 line-clamp-2 text-sm text-brand-900/75">
        {row.comment}
      </p>
      <p className="mt-2 text-xs text-brand-900/65">
        {formatDate(row.created_at)}
      </p>
    </button>
  );
}

function ReviewDecisionPanel({
  reviewId,
  onDecided,
}: Readonly<{ reviewId: string; onDecided: () => void }>) {
  const { data, isPending } = useReviewModerationDetailQuery(reviewId);
  const decide = useReviewModerationMutation(reviewId);
  const [notes, setNotes] = useState('');

  if (isPending || !data) {
    return (
      <Card className="border-brand-800/10">
        <CardContent className="flex items-center gap-2 p-10 text-sm text-brand-900/65">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          Loading review…
        </CardContent>
      </Card>
    );
  }

  const submit = async (action: ReviewModerationAction) => {
    // Taking a review down is a judgement about a named professional and a
    // named client, so the API requires the reason on the record.
    if (action !== 'publish' && !notes.trim()) {
      toastUtils.error(
        'Add a reason first',
        'Hiding or removing a review is recorded against your account.'
      );
      return;
    }
    try {
      await decide.mutateAsync({
        action,
        notes: notes.trim(),
        resolve_reports: true,
      });
      toastUtils.success(
        `Review ${action === 'publish' ? 'kept published' : action === 'hide' ? 'hidden' : 'removed'}`,
        'The decision and your notes are on the audit trail.'
      );
      setNotes('');
      onDecided();
    } catch (error) {
      toastUtils.error(
        'That decision did not go through',
        error instanceof Error ? error.message : 'Please try again.'
      );
    }
  };

  return (
    <Card className="border-brand-800/10">
      <CardContent className="space-y-6 p-6">
        <header className="space-y-1">
          <p className="text-sm text-brand-900/65">Review of</p>
          <h2 className="text-lg font-semibold text-brand-950">
            {data.professional.name}
          </h2>
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Stars rating={data.rating} />
            <Badge
              variant="secondary"
              className={cn('border-0', statusStyles[data.status])}
            >
              {data.status}
            </Badge>
            <span className="text-xs text-brand-900/65">
              {formatDate(data.created_at)}
            </span>
          </div>
        </header>

        <blockquote className="rounded-lg border border-brand-800/10 bg-brand-50/40 p-4 text-sm leading-relaxed text-brand-950">
          {data.comment}
        </blockquote>

        {/* Provenance is most of what the decision turns on: an invited review
            is one the professional solicited and the platform never witnessed. */}
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-xs uppercase tracking-wide text-brand-900/65">
              Author
            </dt>
            <dd className="mt-0.5 text-brand-950">
              {data.author}
              {data.client_email ? (
                <span className="block text-xs text-brand-900/65">
                  {data.client_email}
                </span>
              ) : null}
            </dd>
          </div>
          <div>
            <dt className="text-xs uppercase tracking-wide text-brand-900/65">
              Origin
            </dt>
            <dd className="mt-0.5 text-brand-950">
              {data.is_invited ? 'Invited by the professional' : 'Unprompted'}
              {data.invited_by_email ? (
                <span className="block text-xs text-brand-900/65">
                  invitation sent by {data.invited_by_email}
                </span>
              ) : null}
            </dd>
          </div>
          {data.invited_contact ? (
            <div className="sm:col-span-2">
              <dt className="text-xs uppercase tracking-wide text-brand-900/65">
                Invitation went to
              </dt>
              <dd className="mt-0.5 text-brand-950">
                {data.invited_contact.name} · {data.invited_contact.email}
                {data.invited_contact.phone
                  ? ` · ${data.invited_contact.phone}`
                  : ''}
              </dd>
            </div>
          ) : null}
        </dl>

        {data.reports.length > 0 && (
          <section className="space-y-2">
            <h3 className="text-sm font-semibold text-brand-950">
              Reports ({data.reports.length})
            </h3>
            <ul className="space-y-2">
              {data.reports.map((report) => (
                <li
                  key={`${report.created_at}-${report.reported_by ?? 'anon'}`}
                  className="rounded-lg border border-amber-300/60 bg-amber-50/60 p-3"
                >
                  <p className="flex flex-wrap items-center gap-2 text-sm font-medium text-amber-900">
                    <Flag className="h-3.5 w-3.5" aria-hidden />
                    {report.reason_display}
                    {report.resolved && (
                      <Badge
                        variant="secondary"
                        className="border-0 bg-emerald-100 text-emerald-900"
                      >
                        resolved
                      </Badge>
                    )}
                  </p>
                  {report.details ? (
                    <p className="mt-1 text-sm text-amber-900/85">
                      {report.details}
                    </p>
                  ) : null}
                  <p className="mt-1 text-xs text-amber-900/70">
                    {report.reported_by ?? 'Unknown reporter'} ·{' '}
                    {formatDate(report.created_at)}
                  </p>
                </li>
              ))}
            </ul>
          </section>
        )}

        {data.moderation_notes ? (
          <section className="rounded-lg border border-brand-800/10 p-3">
            <h3 className="text-xs uppercase tracking-wide text-brand-900/65">
              Previous decision
            </h3>
            <p className="mt-1 text-sm text-brand-950">
              {data.moderation_notes}
            </p>
            <p className="mt-1 text-xs text-brand-900/65">
              {data.moderated_by ?? 'Unknown'}
              {data.moderated_at ? ` · ${formatDate(data.moderated_at)}` : ''}
            </p>
          </section>
        ) : null}

        <div className="space-y-3 border-t border-brand-800/10 pt-5">
          <label
            htmlFor="review-decision-notes"
            className="block text-sm font-medium text-brand-900"
          >
            Notes
            <span className="ml-1.5 font-normal text-brand-900/65">
              — required to hide or remove; kept on the audit trail
            </span>
          </label>
          <Textarea
            id="review-decision-notes"
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            placeholder="e.g. The reporter supplied an engagement record showing this client was never a client."
            rows={3}
            disabled={decide.isPending}
          />

          <div className="flex flex-wrap gap-3">
            <Button
              onClick={() => submit('publish')}
              disabled={decide.isPending}
              className="flex-1"
            >
              {decide.isPending ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden />
              ) : null}
              {reviewModerationLabels.publish.label}
            </Button>
            <Button
              variant="outline"
              onClick={() => submit('hide')}
              disabled={decide.isPending}
              className="flex-1 border-brand-800/20"
            >
              {reviewModerationLabels.hide.label}
            </Button>

            {/* Removal is the one that cannot be walked back. */}
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button
                  variant="outline"
                  disabled={decide.isPending}
                  className="flex-1 border-destructive/30 text-destructive hover:bg-destructive/5"
                >
                  {reviewModerationLabels.remove.label}
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Remove this review?</AlertDialogTitle>
                  <AlertDialogDescription>
                    {reviewModerationLabels.remove.description} The client is
                    not told, the rating stops counting toward{' '}
                    {data.professional.name}’s average, and the decision is
                    recorded against your account.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Keep reviewing</AlertDialogCancel>
                  <AlertDialogAction onClick={() => submit('remove')}>
                    Remove it
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
