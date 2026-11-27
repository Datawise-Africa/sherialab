/**
 * `/admin/marketplace` — the verification queue (spec §88–§92).
 *
 * Queue and detail live on one screen rather than two routes: moderating is a
 * repetitive job, and making someone navigate back to the list after every
 * decision is the difference between clearing a queue and abandoning it.
 *
 * The queue is oldest-first, straight from the API — the earliest applicant has
 * waited longest and should be dealt with first.
 */

import { useState } from 'react';
import {
  Ban,
  CheckCircle2,
  Clock,
  Loader2,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { StatCard } from './_components/stat-card';
import { Input } from '~/components/ui/input';
import {
  useModerationQueueQuery,
  useModerationStatsQuery,
  type ModerationKind,
} from '~/features/marketplace';
import type {
  ModerationQueueRow,
  ProfileStatus,
} from '~/lib/types/marketplace';
import { generateSEOTags } from '~/lib/utils/seo';
import { formatDate } from '~/lib/utils/date';

/** The queue shows a dash where a profile has never been submitted. */
const formatDateOrDash = (value: string | null) =>
  value ? formatDate(value) : '—';
import { cn } from '~/lib/utils';

import { ModerationDetailPanel } from './_components/moderation-detail';

export function meta() {
  return generateSEOTags({
    title: 'Marketplace Moderation',
    description: 'Review and verify advocate and law firm profiles.',
  });
}

/** Defaults to what is actually waiting on a decision. */
const PENDING_STATUSES = ['submitted', 'under_review'];

const FILTERS: { label: string; statuses: string[] }[] = [
  { label: 'Awaiting review', statuses: PENDING_STATUSES },
  { label: 'Approved', statuses: ['approved'] },
  { label: 'Rejected', statuses: ['rejected'] },
  { label: 'Suspended', statuses: ['suspended'] },
  { label: 'All', statuses: [] },
];

const STATUS_STYLES: Record<ProfileStatus, string> = {
  draft: 'bg-slate-100 text-slate-700',
  submitted: 'bg-amber-100 text-amber-900',
  under_review: 'bg-sky-100 text-sky-900',
  approved: 'bg-emerald-100 text-emerald-900',
  rejected: 'bg-rose-100 text-rose-900',
  suspended: 'bg-orange-100 text-orange-900',
};

const rowName = (row: ModerationQueueRow) =>
  row.public_name || row.name || row.full_name || row.id;

export default function MarketplaceModerationPage() {
  const [kind, setKind] = useState<ModerationKind>('lawyers');
  const [filterIndex, setFilterIndex] = useState(0);
  const [search, setSearch] = useState('');
  const [searchDraft, setSearchDraft] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const stats = useModerationStatsQuery();
  const queue = useModerationQueueQuery(
    kind,
    FILTERS[filterIndex].statuses,
    search
  );

  const rows = queue.data?.results ?? [];
  const hasQueue = queue.isLoading || rows.length > 0;
  const block = kind === 'lawyers' ? stats.data?.lawyers : stats.data?.firms;

  const switchKind = (next: ModerationKind) => {
    setKind(next);
    setSelectedId(null);
  };

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-light tracking-tight text-brand-950">
          Marketplace moderation
        </h1>
        <p className="mt-1 text-sm text-brand-900/65">
          Verify advocates and firms before their profiles go live. Nothing
          publishes without a decision here.
        </p>
      </header>

      {block && (
        // Same card as Overview — these were two conventions for one object
        // (M8). The icons name the state, and a non-zero queue stays amber.
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            {
              label: 'Awaiting review',
              value: block.pending,
              icon: Clock,
              accent: 'bg-amber-100 text-amber-700',
              highlight: block.pending > 0,
            },
            {
              label: 'Approved',
              value: block.approved,
              icon: CheckCircle2,
              accent: 'bg-teal-100 text-teal-700',
            },
            {
              label: 'Rejected',
              value: block.rejected,
              icon: XCircle,
              accent: 'bg-rose-100 text-rose-700',
            },
            {
              label: 'Suspended',
              value: block.suspended,
              icon: Ban,
              accent: 'bg-brand-100 text-brand-700',
            },
          ].map((stat) => (
            <StatCard
              key={stat.label}
              label={stat.label}
              value={String(stat.value)}
              icon={stat.icon}
              accent={stat.accent}
              highlight={stat.highlight}
            />
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {/* Same grammar as the Applications queue: the product calls them
            advocates everywhere else, and the selected pill looks the same on
            both screens. There is no "All" here — the queue, its stats and the
            detail panel are all per-kind endpoints. */}
        {(['lawyers', 'firms'] as const).map((option) => (
          <Button
            key={option}
            size="sm"
            variant="ghost"
            className={cn(
              'border border-brand-800/10 text-brand-900/70',
              kind === option && 'bg-brand-800 text-brand-50'
            )}
            onClick={() => switchKind(option)}
          >
            {option === 'lawyers' ? 'Advocates' : 'Firms'}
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
            onClick={() => {
              setFilterIndex(index);
              setSelectedId(null);
            }}
          >
            {filter.label}
          </Button>
        ))}

        <form
          className="ml-auto"
          onSubmit={(event) => {
            event.preventDefault();
            setSearch(searchDraft.trim());
          }}
        >
          <Input
            value={searchDraft}
            onChange={(event) => setSearchDraft(event.target.value)}
            placeholder="Search by name"
            className="h-9 w-56"
            aria-label="Search the queue"
          />
        </form>
      </div>

      <div className="flex flex-col gap-6 xl:flex-row">
        <div className={cn('w-full shrink-0', hasQueue && 'xl:w-96')}>
          {queue.isLoading ? (
            <div className="space-y-3">
              {[0, 1, 2].map((key) => (
                <div
                  key={key}
                  className="h-20 animate-pulse rounded-xl border border-brand-800/10 bg-white/60"
                />
              ))}
            </div>
          ) : rows.length === 0 ? (
            <Card className="border-brand-800/10">
              <CardContent className="p-8 text-center">
                <ShieldCheck
                  className="mx-auto h-7 w-7 text-brand-700/25"
                  aria-hidden
                />
                <p className="mt-3 text-sm font-medium text-brand-900/70">
                  Nothing in this queue
                </p>
                {/* The old copy claimed every submission had been dealt with,
                    which is also what an empty queue looks like when nothing
                    has ever been submitted. This is true either way. */}
                <p className="mt-1 text-sm text-brand-900/65">
                  {filterIndex === 0
                    ? 'No profiles are waiting for review.'
                    : 'No profiles match this filter.'}
                </p>
              </CardContent>
            </Card>
          ) : (
            <ul className="space-y-2">
              {rows.map((row) => (
                <li key={row.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(row.id)}
                    className={cn(
                      'w-full rounded-xl border p-4 text-left transition-colors duration-150',
                      selectedId === row.id
                        ? 'border-brand-800 bg-white'
                        : 'border-brand-800/10 bg-white/70 hover:border-brand-800/30'
                    )}
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="truncate text-sm font-medium text-brand-950">
                        {rowName(row)}
                      </span>
                      <Badge className={STATUS_STYLES[row.status]}>
                        {row.status.replace(/_/g, ' ')}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-brand-900/65">
                      Submitted {formatDateOrDash(row.submitted_at)} ·{' '}
                      {row.document_count} document
                      {row.document_count === 1 ? '' : 's'}
                    </p>
                  </button>
                </li>
              ))}
            </ul>
          )}

          {queue.isFetching && !queue.isLoading && (
            <p className="mt-3 flex items-center gap-2 text-xs text-brand-900/65">
              <Loader2 className="h-3 w-3 animate-spin" />
              Refreshing…
            </p>
          )}
        </div>

        {/* Same as the applications queue: an empty queue has nothing to
            select, so the pane telling you to select something is dropped. */}
        {hasQueue && (
          <div className="min-w-0 flex-1">
            {selectedId ? (
              <ModerationDetailPanel
                kind={kind}
                id={selectedId}
                onDecided={() => setSelectedId(null)}
              />
            ) : (
              <Alert>
                <AlertDescription>
                  Select a profile from the queue to review its details,
                  documents and decision history.
                </AlertDescription>
              </Alert>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
