/**
 * `/admin/applications` — the join queue.
 *
 * Distinct from `/admin/marketplace`, which moderates profiles that already
 * exist. This queue decides whether a professional gets in at all: approving
 * here creates the account, publishes the profile and emails a set-password
 * link, all in one action.
 *
 * Queue and detail share one screen for the same reason as the moderation
 * page — reviewing is repetitive, and navigating back to a list after every
 * decision is the difference between clearing a queue and abandoning it.
 */

import { useState } from 'react';
import { Building2, Inbox, Loader2, Scale } from 'lucide-react';

import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Input } from '~/components/ui/input';
import { useApplicationQueueQuery } from '~/features/marketplace';
import type {
  ApplicantType,
  ApplicationQueueEntry,
  ApplicationStatus,
} from '~/lib/types/marketplace';
import { generateSEOTags } from '~/lib/utils/seo';
import { cn } from '~/lib/utils';

import { ApplicationDetailPanel } from './_components/application-detail';
import { formatDate } from '~/lib/utils/date';

export function meta() {
  return generateSEOTags({
    title: 'Join Applications',
    description:
      'Review advocate and law firm applications to join the marketplace.',
  });
}

const FILTERS: { label: string; statuses: ApplicationStatus[] }[] = [
  { label: 'Awaiting review', statuses: ['submitted', 'under_review'] },
  { label: 'Approved', statuses: ['approved'] },
  { label: 'Rejected', statuses: ['rejected'] },
  { label: 'All', statuses: [] },
];

const STATUS_STYLES: Record<ApplicationStatus, string> = {
  submitted: 'bg-amber-100 text-amber-900',
  under_review: 'bg-sky-100 text-sky-900',
  approved: 'bg-emerald-100 text-emerald-900',
  rejected: 'bg-rose-100 text-rose-900',
};

export default function ApplicationsQueuePage() {
  const [filterIndex, setFilterIndex] = useState(0);
  const [type, setType] = useState<ApplicantType | 'all'>('all');
  const [search, setSearch] = useState('');
  const [searchDraft, setSearchDraft] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const queue = useApplicationQueueQuery({
    status: FILTERS[filterIndex].statuses,
    type: type === 'all' ? undefined : type,
    search: search || undefined,
  });

  const rows = queue.data?.results ?? [];

  const reset = (fn: () => void) => {
    fn();
    setSelectedId(null);
  };

  const hasQueue = queue.isPending || rows.length > 0;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-light tracking-tight text-brand-950">
          Join applications
        </h1>
        <p className="mt-1 text-sm text-brand-900/65">
          Verify each practising number and KRA PIN against the Law Society of
          Kenya roll. Approving creates the account and publishes the profile.
        </p>
      </header>

      <div className="flex flex-wrap items-center gap-2">
        {(['all', 'advocate', 'firm'] as const).map((option) => (
          <Button
            key={option}
            size="sm"
            variant="ghost"
            className={cn(
              'border border-brand-800/10 capitalize text-brand-900/70',
              type === option && 'bg-brand-800 text-brand-50'
            )}
            onClick={() => reset(() => setType(option))}
          >
            {option === 'all' ? 'All types' : `${option}s`}
          </Button>
        ))}

        <span className="mx-1 h-5 w-px bg-brand-800/15" aria-hidden />

        {FILTERS.map((filter, index) => (
          <Button
            key={filter.label}
            size="sm"
            variant="ghost"
            className={cn(
              'border border-brand-800/10 text-brand-900/70',
              filterIndex === index && 'bg-brand-800 text-brand-50'
            )}
            onClick={() => reset(() => setFilterIndex(index))}
          >
            {filter.label}
          </Button>
        ))}

        <form
          className="ml-auto"
          onSubmit={(event) => {
            event.preventDefault();
            reset(() => setSearch(searchDraft.trim()));
          }}
        >
          <Input
            value={searchDraft}
            onChange={(event) => setSearchDraft(event.target.value)}
            placeholder="Name, email or number"
            className="h-9 w-60"
            aria-label="Search applications"
          />
        </form>
      </div>

      {/* With nothing in the queue there is nothing to select, so the detail
          pane stops holding half the viewport to say so. */}
      <div
        className={cn(
          'grid gap-6',
          hasQueue && 'lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]'
        )}
      >
        <section aria-label="Application queue" className="space-y-2">
          {queue.isPending ? (
            <div className="flex items-center gap-2 p-6 text-sm text-brand-900/65">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              Loading applications…
            </div>
          ) : null}

          {!queue.isPending && rows.length === 0 ? (
            <Card className="border-dashed border-brand-800/15">
              <CardContent className="flex flex-col items-center gap-2 p-10 text-center">
                <Inbox className="h-8 w-8 text-brand-900/30" aria-hidden />
                <p className="text-sm text-brand-900/65">
                  Nothing here. New applications arrive by email too.
                </p>
              </CardContent>
            </Card>
          ) : null}

          {rows.map((row) => (
            <QueueRow
              key={row.id}
              row={row}
              selected={selectedId === row.id}
              onSelect={() => setSelectedId(row.id)}
            />
          ))}
        </section>

        {hasQueue && (
          <section aria-label="Application detail">
            {selectedId ? (
              <ApplicationDetailPanel
                applicationId={selectedId}
                onDecided={() => setSelectedId(null)}
              />
            ) : (
              <Card className="border-dashed border-brand-800/15">
                <CardContent className="p-10 text-center text-sm text-brand-900/65">
                  Select an application to review it.
                </CardContent>
              </Card>
            )}
          </section>
        )}
      </div>
    </div>
  );
}

function QueueRow({
  row,
  selected,
  onSelect,
}: Readonly<{
  row: ApplicationQueueEntry;
  selected: boolean;
  onSelect: () => void;
}>) {
  const Icon = row.applicant_type === 'firm' ? Building2 : Scale;

  return (
    <button
      type="button"
      onClick={onSelect}
      aria-current={selected}
      className={cn(
        'w-full rounded-lg border p-4 text-left transition-colors',
        selected
          ? 'border-brand-600 bg-white ring-1 ring-brand-600'
          : 'border-brand-800/10 bg-white/60 hover:border-brand-400 hover:bg-white'
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-2.5">
          <Icon
            className="mt-0.5 h-4 w-4 shrink-0 text-brand-900/65"
            aria-hidden
          />
          <div className="min-w-0">
            <p className="truncate font-medium text-brand-950">
              {row.display_name}
            </p>
            <p className="truncate text-xs text-brand-900/65">
              {row.contact_email}
            </p>
          </div>
        </div>
        <span
          className={cn(
            'shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium',
            STATUS_STYLES[row.status]
          )}
        >
          {row.status.replace('_', ' ')}
        </span>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-brand-900/65">
        <span className="font-mono text-brand-900/75">
          {row.credential || '—'}
        </span>
        {row.applicant_type === 'firm' ? (
          <span>
            {row.roster_size} advocate{row.roster_size === 1 ? '' : 's'} to
            verify
          </span>
        ) : null}
        <span className="ml-auto">{formatDate(row.submitted_at)}</span>
      </div>
    </button>
  );
}
