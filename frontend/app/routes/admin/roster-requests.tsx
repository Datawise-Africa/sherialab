/**
 * `/admin/roster-requests` — firms asking to add an advocate.
 *
 * A separate queue from join applications on purpose. The decision here is
 * narrow — one practising number to check on the Law Society of Kenya roll, no
 * account to create — and folding it into the join queue would bury a
 * two-minute check behind applications that take far longer.
 *
 * What approving does is not narrow, though, and the screen says so: the
 * advocate goes onto that firm's public page, and the areas they practise
 * become part of what the firm is found under in search.
 */

import { useState } from 'react';
import { Building2, Inbox, Loader2, TriangleAlert } from 'lucide-react';

import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Textarea } from '~/components/ui/textarea';
import {
  useRosterRequestDecisionMutation,
  useRosterRequestQueueQuery,
} from '~/features/marketplace';
import type {
  ApplicationStatus,
  RosterRequestQueueEntry,
} from '~/lib/types/marketplace';
import { formatDate } from '~/lib/utils/date';
import { generateSEOTags } from '~/lib/utils/seo';
import { toastUtils } from '~/lib/utils/toast';
import { cn } from '~/lib/utils';

export function meta() {
  return generateSEOTags({
    title: 'Advocates to verify',
    description:
      'Review advocates that law firms have asked to add to their roster.',
  });
}

const FILTERS: { label: string; statuses: ApplicationStatus[] }[] = [
  { label: 'Awaiting review', statuses: ['submitted', 'under_review'] },
  { label: 'Approved', statuses: ['approved'] },
  { label: 'Rejected', statuses: ['rejected'] },
  { label: 'All', statuses: [] },
];

export default function RosterRequestQueuePage() {
  const [filterIndex, setFilterIndex] = useState(0);
  const queue = useRosterRequestQueueQuery(FILTERS[filterIndex].statuses);
  const rows = queue.data ?? [];

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-light tracking-tight text-brand-950">
          Advocates to verify
        </h1>
        <p className="mt-1 max-w-prose text-sm text-brand-900/65">
          Firms asking to add someone to their roster. Check each practising
          number on the Law Society of Kenya roll — approving lists the advocate
          on that firm&apos;s page and adds what they practise to what the firm
          is found under.
        </p>
      </header>

      <div className="flex flex-wrap items-center gap-2">
        {FILTERS.map((filter, index) => (
          <Button
            key={filter.label}
            size="sm"
            variant="ghost"
            className={cn(
              'border border-brand-800/10 text-brand-900/70',
              filterIndex === index && 'bg-brand-800 text-brand-50'
            )}
            onClick={() => setFilterIndex(index)}
          >
            {filter.label}
          </Button>
        ))}
      </div>

      {queue.isPending ? (
        <div className="flex items-center gap-2 p-6 text-sm text-brand-900/65">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          Loading requests…
        </div>
      ) : null}

      {!queue.isPending && rows.length === 0 ? (
        <Card className="border-dashed border-brand-800/15">
          <CardContent className="flex flex-col items-center gap-2 p-10 text-center">
            <Inbox className="h-8 w-8 text-brand-900/30" aria-hidden />
            <p className="text-sm text-brand-900/65">
              Nothing here. New requests arrive by email too.
            </p>
          </CardContent>
        </Card>
      ) : null}

      <div className="space-y-3">
        {rows.map((row) => (
          <RequestCard key={row.id} row={row} />
        ))}
      </div>
    </div>
  );
}

function RequestCard({ row }: Readonly<{ row: RosterRequestQueueEntry }>) {
  const [notes, setNotes] = useState('');
  const decide = useRosterRequestDecisionMutation();

  const open = row.status === 'submitted' || row.status === 'under_review';

  const act = async (action: 'approve' | 'reject') => {
    if (action === 'reject' && !notes.trim()) {
      toastUtils.error(
        'Say why',
        'The firm is shown this text, so a rejection needs a reason.'
      );
      return;
    }
    try {
      await decide.mutateAsync({ id: row.id, action, notes: notes.trim() });
      toastUtils.success(
        action === 'approve'
          ? `${row.full_name} added to ${row.firm_name}`
          : 'Request rejected',
        action === 'approve'
          ? 'They now appear on the firm’s page.'
          : 'The firm has been told why.'
      );
    } catch (error) {
      toastUtils.error(
        'That decision was not recorded',
        error instanceof Error ? error.message : undefined
      );
    }
  };

  return (
    <Card className="border-brand-800/10">
      <CardContent className="space-y-4 p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="font-medium text-brand-950">{row.full_name}</p>
            <p className="mt-0.5 flex items-center gap-1.5 text-sm text-brand-900/65">
              <Building2 className="h-3.5 w-3.5 shrink-0" aria-hidden />
              <span className="truncate">{row.firm_name}</span>
            </p>
          </div>
          <div className="text-right text-xs text-brand-900/65">
            <code className="rounded bg-brand-50 px-2 py-1 font-mono text-brand-900">
              {row.practising_number}
            </code>
            <p className="mt-1">{formatDate(row.requested_at)}</p>
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {row.practice_areas.map((area) => (
            <span
              key={area}
              className="rounded-full bg-brand-50 px-2.5 py-1 text-xs text-brand-900/80"
            >
              {area}
            </span>
          ))}
        </div>

        {row.focus ? (
          <p className="text-sm text-brand-900/65">{row.focus}</p>
        ) : null}

        {row.credential_conflicts.length > 0 ? (
          <div className="rounded-lg border border-amber-300 bg-amber-50 p-3">
            <p className="flex items-center gap-1.5 text-xs font-medium text-amber-900">
              <TriangleAlert className="h-3.5 w-3.5" aria-hidden />
              Already on the platform
            </p>
            <ul className="mt-1.5 space-y-1 text-xs text-amber-900/90">
              {row.credential_conflicts.map((conflict) => (
                <li key={conflict}>{conflict}</li>
              ))}
            </ul>
            {/* Reported, not enforced: an advocate may legitimately hold their
                own listing and practise at a firm. */}
            <p className="mt-1.5 text-xs text-amber-900/70">
              Not a blocker — an advocate can hold their own listing and
              practise at a firm. Check it is the same person.
            </p>
          </div>
        ) : null}

        {row.requested_by_email ? (
          <p className="text-xs text-brand-900/50">
            Asked by {row.requested_by_email}
          </p>
        ) : null}

        {open ? (
          <div className="space-y-3 border-t border-brand-800/10 pt-4">
            <Textarea
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              placeholder="Reason — required to reject, shown to the firm"
              rows={2}
              aria-label={`Notes for ${row.full_name}`}
            />
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                disabled={decide.isPending}
                onClick={() => act('approve')}
              >
                {decide.isPending ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden />
                ) : null}
                Approve — add to firm
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={decide.isPending}
                onClick={() => act('reject')}
              >
                Reject
              </Button>
            </div>
          </div>
        ) : (
          <p className="border-t border-brand-800/10 pt-3 text-xs text-brand-900/65">
            {row.status === 'approved' ? 'Approved' : 'Rejected'}
            {row.reviewed_at ? ` on ${formatDate(row.reviewed_at)}` : ''}
            {row.review_notes ? ` — ${row.review_notes}` : ''}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
