/**
 * `/admin/logs` — the server's own log, for an administrator without a shell.
 *
 * The question this page answers is "is anything wrong right now?", and it
 * answers it before a word is read: errors are red, warnings amber, ordinary
 * activity green. The counts at the top say how many of each are in the window,
 * so a quiet day is visibly quiet.
 *
 * Colour is never the only signal — each row is also labelled with its level
 * and grouped under a coloured rail, so the page still works for a reader who
 * cannot separate red from green.
 *
 * The API reads a bounded tail of the file rather than the whole thing; when
 * the file is longer than that window the page says so, instead of implying the
 * log begins where the reading started.
 */

import { useState } from 'react';
import { AlertTriangle, Info, Loader2, RefreshCw, XCircle } from 'lucide-react';

import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Input } from '~/components/ui/input';
import { useSystemLogsQuery } from '~/features/admin/queries';
import type {
  SystemLogEntry,
  SystemLogSeverity,
  SystemLogSource,
} from '~/lib/schema/admin.schema';
import { generateSEOTags } from '~/lib/utils/seo';
import { cn } from '~/lib/utils';

export function meta() {
  return generateSEOTags({
    title: 'System Logs',
    description: 'Server activity, warnings and errors.',
  });
}

const SOURCES: { value: SystemLogSource; label: string; hint: string }[] = [
  { value: 'audit', label: 'Audit', hint: 'What the platform recorded' },
  { value: 'debug', label: 'Debug', hint: 'Everything Django had to say' },
];

const LEVEL_FILTERS: { label: string; levels: string[] }[] = [
  { label: 'Everything', levels: [] },
  { label: 'Needs attention', levels: ['ERROR', 'CRITICAL', 'WARNING'] },
  { label: 'Errors only', levels: ['ERROR', 'CRITICAL'] },
];

const SEVERITY_STYLES: Record<
  SystemLogSeverity,
  { rail: string; chip: string; icon: typeof Info; label: string }
> = {
  error: {
    rail: 'border-l-rose-500 bg-rose-50/60 dark:bg-rose-950/20',
    chip: 'bg-rose-100 text-rose-900 dark:bg-rose-900/40 dark:text-rose-100',
    icon: XCircle,
    label: 'Error',
  },
  warning: {
    rail: 'border-l-amber-500 bg-amber-50/60 dark:bg-amber-950/20',
    chip: 'bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-100',
    icon: AlertTriangle,
    label: 'Warning',
  },
  ok: {
    rail: 'border-l-emerald-500 bg-emerald-50/40 dark:bg-emerald-950/15',
    chip: 'bg-emerald-100 text-emerald-900 dark:bg-emerald-900/40 dark:text-emerald-100',
    icon: Info,
    label: 'Normal',
  },
};

const PAGE_SIZE = 50;

export default function SystemLogsPage() {
  const [source, setSource] = useState<SystemLogSource>('audit');
  const [filterIndex, setFilterIndex] = useState(0);
  const [search, setSearch] = useState('');
  const [searchDraft, setSearchDraft] = useState('');
  const [page, setPage] = useState(1);

  const query = useSystemLogsQuery({
    source,
    levels: LEVEL_FILTERS[filterIndex].levels,
    q: search || undefined,
    page,
    page_size: PAGE_SIZE,
  });

  const data = query.data;
  const entries = data?.results ?? [];
  const counts = data?.severity_counts;
  const totalPages = Math.max(1, Math.ceil((data?.count ?? 0) / PAGE_SIZE));

  // Any change of question starts at the top: page 4 of the old filter is not
  // page 4 of the new one.
  const reset = (change: () => void) => {
    change();
    setPage(1);
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-brand-950">System logs</h1>
          <p className="mt-1 text-sm text-brand-900/65">
            What the server has been doing, newest first.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => query.refetch()}
          disabled={query.isFetching}
        >
          <RefreshCw
            className={cn('size-4', query.isFetching && 'animate-spin')}
            aria-hidden
          />
          Refresh
        </Button>
      </header>

      {counts ? (
        <div className="mt-5 grid grid-cols-3 gap-3">
          <SeverityTile severity="error" label="Errors" value={counts.error} />
          <SeverityTile
            severity="warning"
            label="Warnings"
            value={counts.warning}
          />
          <SeverityTile severity="ok" label="Normal" value={counts.ok} />
        </div>
      ) : null}

      <div className="mt-6 flex flex-wrap items-center gap-2">
        <div className="flex rounded-full border border-brand-900/15 p-0.5">
          {SOURCES.map((option) => (
            <button
              key={option.value}
              type="button"
              title={option.hint}
              aria-pressed={source === option.value}
              onClick={() => reset(() => setSource(option.value))}
              className={cn(
                'rounded-full px-3 py-1 text-xs font-medium transition-colors',
                source === option.value
                  ? 'bg-brand-800 text-brand-50'
                  : 'text-brand-900/70 hover:text-brand-950'
              )}
            >
              {option.label}
            </button>
          ))}
        </div>

        {LEVEL_FILTERS.map((filter, index) => (
          <button
            key={filter.label}
            type="button"
            aria-pressed={filterIndex === index}
            onClick={() => reset(() => setFilterIndex(index))}
            className={cn(
              'rounded-full border px-3 py-1 text-xs font-medium transition-colors',
              filterIndex === index
                ? 'border-brand-800 bg-brand-800 text-brand-50'
                : 'border-brand-900/15 text-brand-900/70 hover:text-brand-950'
            )}
          >
            {filter.label}
          </button>
        ))}

        <form
          className="ml-auto flex gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            reset(() => setSearch(searchDraft.trim()));
          }}
        >
          <Input
            value={searchDraft}
            onChange={(event) => setSearchDraft(event.target.value)}
            placeholder="Search messages"
            className="h-8 w-48 text-xs"
            aria-label="Search log messages"
          />
          <Button type="submit" size="sm" variant="outline">
            Search
          </Button>
        </form>
      </div>

      {data?.truncated ? (
        <p className="mt-3 text-xs text-brand-900/55">
          This file is larger than one page can hold — showing its most recent
          part.
        </p>
      ) : null}

      <div className="mt-4 space-y-2">
        {query.isLoading ? (
          <Card>
            <CardContent className="flex items-center gap-2 py-10 text-sm text-brand-900/65">
              <Loader2 className="size-4 animate-spin" aria-hidden />
              Reading the log…
            </CardContent>
          </Card>
        ) : null}

        {query.isError ? (
          <Card>
            <CardContent className="py-10 text-sm text-rose-700">
              The log could not be read. The file may not exist yet on this
              server.
            </CardContent>
          </Card>
        ) : null}

        {!query.isLoading && !query.isError && entries.length === 0 ? (
          <Card>
            <CardContent className="py-10 text-center text-sm text-brand-900/65">
              Nothing matches. On the audit log that is usually good news.
            </CardContent>
          </Card>
        ) : null}

        {entries.map((entry, index) => (
          <LogRow key={`${entry.timestamp}-${index}`} entry={entry} />
        ))}
      </div>

      {totalPages > 1 ? (
        <nav
          aria-label="Log pages"
          className="mt-5 flex items-center justify-between text-sm"
        >
          <Button
            variant="outline"
            size="sm"
            disabled={page <= 1}
            onClick={() => setPage((current) => Math.max(1, current - 1))}
          >
            Newer
          </Button>
          <span className="text-xs text-brand-900/65">
            Page {page} of {totalPages} · {data?.count ?? 0} entries
          </span>
          <Button
            variant="outline"
            size="sm"
            disabled={page >= totalPages}
            onClick={() =>
              setPage((current) => Math.min(totalPages, current + 1))
            }
          >
            Older
          </Button>
        </nav>
      ) : null}
    </div>
  );
}

function SeverityTile({
  severity,
  label,
  value,
}: Readonly<{ severity: SeverityKey; label: string; value: number }>) {
  const style = SEVERITY_STYLES[severity];
  const Icon = style.icon;

  return (
    <div
      className={cn(
        'rounded-xl border border-brand-900/10 border-l-4 px-4 py-3',
        style.rail
      )}
    >
      <div className="flex items-center gap-2 text-xs font-medium text-brand-900/70">
        <Icon className="size-4" aria-hidden />
        {label}
      </div>
      <p className="mt-1 text-2xl font-semibold text-brand-950">{value}</p>
    </div>
  );
}

type SeverityKey = SystemLogSeverity;

function LogRow({ entry }: Readonly<{ entry: SystemLogEntry }>) {
  const style = SEVERITY_STYLES[entry.severity];
  const Icon = style.icon;
  // A traceback arrives as one entry with newlines; it is the body of the
  // message, not twenty rows.
  const [summary, ...rest] = entry.message.split('\n');

  return (
    <article
      className={cn(
        'rounded-lg border border-brand-900/10 border-l-4 px-4 py-3',
        style.rail
      )}
    >
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span
          className={cn(
            'inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium',
            style.chip
          )}
        >
          <Icon className="size-3" aria-hidden />
          {entry.level}
        </span>
        <span className="font-mono text-brand-900/60">{entry.timestamp}</span>
        <span className="text-brand-900/60">{entry.logger}</span>
        <span className="ml-auto font-mono text-brand-900/45">
          {entry.origin}
        </span>
      </div>

      <p className="mt-2 break-words font-mono text-[13px] text-brand-950">
        {summary}
      </p>

      {rest.length > 0 ? (
        <details className="mt-2">
          <summary className="cursor-pointer text-xs text-brand-900/65">
            {rest.length} more {rest.length === 1 ? 'line' : 'lines'}
          </summary>
          <pre className="mt-2 overflow-x-auto rounded bg-brand-900/5 p-3 text-[12px] leading-relaxed text-brand-900/80">
            {rest.join('\n')}
          </pre>
        </details>
      ) : null}
    </article>
  );
}
