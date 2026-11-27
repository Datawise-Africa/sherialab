import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';
import {
  AlertCircle,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Search,
  SlidersHorizontal,
  ThumbsDown,
  ThumbsUp,
  X,
} from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '~/components/ui/card';
import { DateField } from '~/components/ui/date-field';
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from '~/components/ui/sheet';
import { Input } from '~/components/ui/input';
import { Label } from '~/components/ui/label';
import { LoadingIndicator } from '~/components/loading-indicator';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '~/components/ui/select';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '~/components/ui/table';
import { useChatLogsQuery } from '~/features/admin';
import { paginationDefault } from '~/lib/constants/pagination';
import {
  chatLogOrderingSchema,
  feedbackEnumSchema,
  type ChatLogOrdering,
  type ChatLogsQueryParams,
  type FeedbackFilter,
} from '~/lib/schema/admin.schema';
import { generateSEOTags } from '~/lib/utils/seo';
import { formatDateTime } from '~/lib/utils/date';
import { cn } from '~/lib/utils';
import { stripMarkdown } from '~/lib/utils/text';

export function meta() {
  return generateSEOTags({
    title: 'Chat Logs',
    description:
      'Review anonymous chatbot interactions, filter by feedback, and drill into individual turns.',
  });
}

const FEEDBACK_OPTIONS: { value: FeedbackFilter; label: string }[] = [
  { value: 'any', label: 'All feedback' },
  { value: 'liked', label: 'Liked only' },
  { value: 'disliked', label: 'Disliked only' },
  { value: 'none', label: 'No feedback' },
];

const PAGE_SIZE_OPTIONS = [10, 20, 50, 100];

const orderingOptions: { value: ChatLogOrdering; label: string }[] = [
  { value: 'newest', label: 'Newest first' },
  { value: 'oldest', label: 'Oldest first' },
  { value: 'liked', label: 'Liked first' },
  { value: 'disliked', label: 'Disliked first' },
];

function parseOrdering(raw: string | null): ChatLogOrdering {
  const parsed = chatLogOrderingSchema.safeParse(raw);
  return parsed.success ? parsed.data : 'newest';
}

function parseFeedback(raw: string | null): FeedbackFilter {
  const parsed = feedbackEnumSchema.safeParse(raw);
  return parsed.success ? parsed.data : 'any';
}

function parsePositiveInt(raw: string | null, fallback: number) {
  if (!raw) return fallback;
  const n = Number.parseInt(raw, 10);
  return Number.isFinite(n) && n > 0 ? n : fallback;
}

function errorMessage(err: unknown): string {
  if (err instanceof Error) return err.message;
  return 'Failed to load chat logs.';
}

export default function AdminChatLogsIndex() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const queryParams = useMemo<ChatLogsQueryParams>(
    () => ({
      q: searchParams.get('q') ?? undefined,
      date_from: searchParams.get('date_from') ?? undefined,
      date_to: searchParams.get('date_to') ?? undefined,
      feedback: parseFeedback(searchParams.get('feedback')),
      ordering: parseOrdering(searchParams.get('ordering')),
      session_id: searchParams.get('session_id') ?? undefined,
      page: parsePositiveInt(searchParams.get('page'), 1),
      page_size: parsePositiveInt(
        searchParams.get('page_size'),
        paginationDefault.pageSize
      ),
    }),
    [searchParams]
  );

  const [searchDraft, setSearchDraft] = useState(queryParams.q ?? '');
  const [sessionDraft, setSessionDraft] = useState(
    queryParams.session_id ?? ''
  );

  useEffect(() => {
    setSearchDraft(queryParams.q ?? '');
  }, [queryParams.q]);

  useEffect(() => {
    setSessionDraft(queryParams.session_id ?? '');
  }, [queryParams.session_id]);

  const chatLogsQuery = useChatLogsQuery(queryParams);

  const updateParams = (updates: Record<string, string | null>) => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        Object.entries(updates).forEach(([key, value]) => {
          if (value === null || value === '') {
            next.delete(key);
          } else {
            next.set(key, value);
          }
        });
        // Any filter change resets pagination unless caller overrode `page`.
        if (!('page' in updates)) {
          next.delete('page');
        }
        return next;
      },
      { replace: true }
    );
  };

  const applySearch = (e: React.FormEvent) => {
    e.preventDefault();
    updateParams({
      q: searchDraft.trim() || null,
      session_id: sessionDraft.trim() || null,
    });
  };

  const [filtersOpen, setFiltersOpen] = useState(false);

  const clearFilters = () => {
    setSearchDraft('');
    setSessionDraft('');
    setSearchParams({}, { replace: true });
  };

  const activeFilterCount = [
    queryParams.q,
    queryParams.date_from,
    queryParams.date_to,
    queryParams.session_id,
    queryParams.feedback && queryParams.feedback !== 'any'
      ? queryParams.feedback
      : null,
  ].filter(Boolean).length;

  const pageSize = queryParams.page_size ?? paginationDefault.pageSize;
  const page = queryParams.page ?? 1;
  const data = chatLogsQuery.data;
  const totalPages = data ? Math.max(1, Math.ceil(data.count / pageSize)) : 1;
  const canPrev = page > 1;
  const canNext = data ? page < totalPages : false;
  const hasNoResults =
    !chatLogsQuery.isLoading && data !== undefined && data.results.length === 0;

  // The filters ride along so "back to chat logs" from a transcript returns
  // to the same result set.
  const logHref = (id: string) => {
    const qs = searchParams.toString();
    return `/admin/chat-logs/${id}${qs ? `?${qs}` : ''}`;
  };

  const rangeStart = data && data.count > 0 ? (page - 1) * pageSize + 1 : 0;
  const rangeEnd =
    data && data.count > 0 ? Math.min(page * pageSize, data.count) : 0;

  const renderFilters = (idPrefix: string) => (
    <form
      onSubmit={(event) => {
        applySearch(event);
        setFiltersOpen(false);
      }}
      className="grid gap-4 md:grid-cols-2 lg:grid-cols-6"
    >
      <div className="space-y-1.5 lg:col-span-2">
        <Label htmlFor={`${idPrefix}-search`}>Search</Label>
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-brand-900/65" />
          <Input
            id={`${idPrefix}-search`}
            placeholder="Match query or response…"
            value={searchDraft}
            onChange={(e) => setSearchDraft(e.target.value)}
            className="pl-9"
          />
        </div>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor={`${idPrefix}-date_from`}>From</Label>
        <DateField
          id={`${idPrefix}-date_from`}
          value={queryParams.date_from ?? null}
          onChange={(date_from) => updateParams({ date_from })}
          toDate={queryParams.date_to}
          placeholder="Any date"
        />
      </div>

      <div className="space-y-1.5">
        <Label htmlFor={`${idPrefix}-date_to`}>To</Label>
        <DateField
          id={`${idPrefix}-date_to`}
          value={queryParams.date_to ?? null}
          onChange={(date_to) => updateParams({ date_to })}
          fromDate={queryParams.date_from}
          placeholder="Any date"
        />
      </div>

      <div className="space-y-1.5">
        <Label>Feedback</Label>
        <Select
          value={queryParams.feedback ?? 'any'}
          onValueChange={(v) =>
            updateParams({ feedback: v === 'any' ? null : v })
          }
        >
          <SelectTrigger className="w-full">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {FEEDBACK_OPTIONS.map((opt) => (
              <SelectItem key={opt.value} value={opt.value}>
                {opt.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {/* A raw UUID is not something anyone types from memory — it is pasted,
          usually from a row on this very table. Sitting beside Search it read
          as a first-class way to find a conversation (M10). Folded away, and
          open when it is actually carrying a value. */}
      <details
        className="group md:col-span-2 lg:col-span-6"
        open={Boolean(sessionDraft)}
      >
        <summary className="inline-flex cursor-pointer list-none items-center gap-1.5 text-sm text-brand-900/70 hover:text-brand-950">
          <ChevronRight className="h-3.5 w-3.5 transition-transform group-open:rotate-90" />
          Find one session by ID
        </summary>
        <div className="mt-2 max-w-md space-y-1.5">
          <Label htmlFor={`${idPrefix}-session_id`}>Session ID</Label>
          <Input
            id={`${idPrefix}-session_id`}
            placeholder="Paste a session UUID"
            value={sessionDraft}
            onChange={(e) => setSessionDraft(e.target.value)}
          />
        </div>
      </details>

      <div className="flex flex-col items-stretch gap-2 md:col-span-2 md:flex-row md:items-end lg:col-span-6">
        <Button
          type="submit"
          className="bg-brand-600 text-white hover:bg-brand-500"
        >
          Apply
        </Button>
        {activeFilterCount > 0 && (
          <Button
            type="button"
            variant="ghost"
            onClick={clearFilters}
            className="text-brand-900/70 hover:text-brand-950"
          >
            <X className="h-4 w-4" />
            Clear ({activeFilterCount})
          </Button>
        )}
      </div>
    </form>
  );

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold tracking-tight text-brand-950">
          Chat logs
        </h1>
        <p className="text-sm text-brand-900/65">
          All interactions are anonymous. Click a row for the full transcript.
        </p>
      </header>

      {/* Desktop keeps the filters in view; a phone does not have the room,
          so there they live in a sheet — full height, one field per row,
          instead of five stacked fields pushing the logs off-screen. */}
      <Card className="hidden border-brand-900/10 md:block">
        <CardHeader>
          <CardTitle className="text-base text-brand-950">Filters</CardTitle>
        </CardHeader>
        <CardContent>{renderFilters('desktop')}</CardContent>
      </Card>

      {/* The table headers do the sorting on desktop; the mobile list has no
          headers, so the same choice is a select. */}
      <div className="flex items-center gap-2 md:hidden">
        <Select
          value={queryParams.ordering ?? 'newest'}
          onValueChange={(v) => updateParams({ ordering: v })}
        >
          <SelectTrigger className="w-full" aria-label="Sort chat logs">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {orderingOptions.map((option) => (
              <SelectItem key={option.value} value={option.value}>
                {option.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <Sheet open={filtersOpen} onOpenChange={setFiltersOpen}>
        <SheetTrigger asChild>
          <Button
            type="button"
            variant="outline"
            className="w-full justify-start border-brand-900/15 text-brand-950 md:hidden"
          >
            <SlidersHorizontal className="h-4 w-4 text-brand-900/65" />
            Filters
            {activeFilterCount > 0 && (
              <span className="ml-auto rounded-full bg-brand-600 px-2 py-0.5 text-xs font-medium text-white">
                {activeFilterCount}
              </span>
            )}
          </Button>
        </SheetTrigger>
        <SheetContent
          side="bottom"
          className="max-h-[85vh] rounded-t-2xl border-brand-900/10 md:hidden"
        >
          <SheetHeader className="border-b border-brand-900/10 px-4 py-4">
            <SheetTitle className="text-brand-950">Filters</SheetTitle>
          </SheetHeader>
          <div className="px-4 py-4">{renderFilters('mobile')}</div>
        </SheetContent>
      </Sheet>

      {chatLogsQuery.isError && (
        <Alert className="border-red-200 bg-red-50 text-red-700">
          <AlertCircle className="h-4 w-4 text-red-500" />
          <AlertDescription>
            {errorMessage(chatLogsQuery.error)}
          </AlertDescription>
        </Alert>
      )}

      <Card className="border-brand-900/10">
        <CardContent className="p-0">
          {chatLogsQuery.isLoading && !data ? (
            <div className="flex justify-center py-16">
              <LoadingIndicator size="lg" />
            </div>
          ) : hasNoResults ? (
            <div className="flex flex-col items-center justify-center gap-2 py-16 text-center">
              <p className="text-sm font-medium text-brand-950">
                {activeFilterCount > 0
                  ? 'No chat logs match these filters.'
                  : 'No chat logs yet.'}
              </p>
              {activeFilterCount === 0 && (
                <p className="text-sm text-brand-900/65">
                  Questions asked through Ask Sheria Lab appear here.
                </p>
              )}
              {activeFilterCount > 0 && (
                <Button
                  variant="ghost"
                  onClick={clearFilters}
                  className="text-brand-900/70 hover:text-brand-950"
                >
                  Clear filters
                </Button>
              )}
            </div>
          ) : (
            <>
              {/* Four columns inside a phone leaves every one of them
                  truncated, so below `md` a log is a row you can actually
                  read: question, answer, then when and how it was rated. */}
              <ul className="divide-y divide-brand-900/10 md:hidden">
                {data?.results.map((log) => (
                  <li key={log.id}>
                    <Link to={logHref(log.id)} className="block px-4 py-3.5">
                      <p className="line-clamp-2 text-sm font-medium text-brand-950">
                        {log.query_preview}
                      </p>
                      <p className="mt-1 line-clamp-2 text-sm text-brand-900/70">
                        {stripMarkdown(log.response_preview)}
                      </p>
                      <div className="mt-2 flex items-center gap-2">
                        <span className="text-xs text-brand-900/65">
                          {formatDateTime(log.created_at)}
                        </span>
                        <FeedbackBadge liked={log.feedback?.liked ?? null} />
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>

              <div className="hidden overflow-x-auto md:block">
                <Table>
                  <TableHeader>
                    <TableRow className="bg-brand-50/60 hover:bg-brand-50/60">
                      <TableHead className="w-[36%]">Query</TableHead>
                      <TableHead className="w-[36%]">Response</TableHead>
                      {/* The two columns worth ordering by. A header that sorts
                        is a button, not a label with a click handler. */}
                      <TableHead className="w-[12%]">
                        <SortHeader
                          label="Feedback"
                          ordering={queryParams.ordering ?? 'newest'}
                          ascending="liked"
                          descending="disliked"
                          onSort={(ordering) => updateParams({ ordering })}
                        />
                      </TableHead>
                      <TableHead className="w-[16%]">
                        <SortHeader
                          label="Timestamp"
                          ordering={queryParams.ordering ?? 'newest'}
                          ascending="oldest"
                          descending="newest"
                          onSort={(ordering) => updateParams({ ordering })}
                        />
                      </TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data?.results.map((log) => {
                      const to = logHref(log.id);
                      return (
                        <TableRow
                          key={log.id}
                          className="cursor-pointer hover:bg-brand-50/70"
                          onClick={(e) => {
                            if ((e.target as HTMLElement).closest('a')) return;
                            navigate(to);
                          }}
                        >
                          <TableCell className="align-top">
                            <Link
                              to={to}
                              className="line-clamp-2 text-sm font-medium text-brand-950 hover:underline"
                            >
                              {log.query_preview}
                            </Link>
                          </TableCell>
                          <TableCell className="align-top">
                            {/* The stored answer is markdown; a table cell one
                              line tall cannot render it, so the syntax was
                              showing as literal `**` and `##`. */}
                            <p className="line-clamp-2 text-sm text-brand-900/70">
                              {stripMarkdown(log.response_preview)}
                            </p>
                          </TableCell>
                          <TableCell className="align-top">
                            <FeedbackBadge
                              liked={log.feedback?.liked ?? null}
                            />
                          </TableCell>
                          <TableCell className="align-top text-sm text-brand-900/70">
                            {formatDateTime(log.created_at)}
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {data && data.count > 0 && (
        <div className="flex flex-col items-center justify-between gap-3 sm:flex-row">
          <p className="text-sm text-brand-900/65">
            Showing{' '}
            <span className="font-medium text-brand-950">
              {rangeStart.toLocaleString()}–{rangeEnd.toLocaleString()}
            </span>{' '}
            of{' '}
            <span className="font-medium text-brand-950">
              {data.count.toLocaleString()}
            </span>
          </p>

          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 text-sm text-brand-900/70">
              <span>Per page</span>
              <Select
                value={String(pageSize)}
                onValueChange={(v) => updateParams({ page_size: v })}
              >
                <SelectTrigger size="sm" className="w-[88px]">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {PAGE_SIZE_OPTIONS.map((size) => (
                    <SelectItem key={size} value={String(size)}>
                      {size}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="flex items-center gap-1">
              <Button
                variant="outline"
                size="icon"
                onClick={() => updateParams({ page: String(page - 1) })}
                disabled={!canPrev || chatLogsQuery.isFetching}
              >
                <ChevronLeft className="h-4 w-4" />
              </Button>
              <span className="px-2 text-sm text-brand-900/75">
                Page {page} of {totalPages.toLocaleString()}
              </span>
              <Button
                variant="outline"
                size="icon"
                onClick={() => updateParams({ page: String(page + 1) })}
                disabled={!canNext || chatLogsQuery.isFetching}
              >
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function SortHeader({
  label,
  ordering,
  ascending,
  descending,
  onSort,
}: Readonly<{
  label: string;
  ordering: ChatLogOrdering;
  /** The two orderings this column toggles between. */
  ascending: ChatLogOrdering;
  descending: ChatLogOrdering;
  onSort: (ordering: ChatLogOrdering) => void;
}>) {
  const active = ordering === ascending || ordering === descending;
  const next = ordering === descending ? ascending : descending;

  return (
    <button
      type="button"
      onClick={() => onSort(next)}
      aria-label={`Sort by ${label.toLowerCase()}`}
      className={cn(
        'flex items-center gap-1 rounded transition-colors hover:text-brand-950',
        active ? 'text-brand-950' : 'text-brand-900/70'
      )}
    >
      {label}
      <ArrowUpDown
        className={cn('h-3.5 w-3.5', active ? 'opacity-100' : 'opacity-40')}
        aria-hidden
      />
    </button>
  );
}

function FeedbackBadge({ liked }: Readonly<{ liked: boolean | null }>) {
  if (liked === null) {
    return (
      <Badge
        variant="outline"
        className="border-brand-900/10 text-brand-900/65"
      >
        —
      </Badge>
    );
  }
  if (liked) {
    return (
      <Badge className="bg-brand-100 text-brand-800 hover:bg-brand-100">
        <ThumbsUp className="h-3 w-3" />
        Liked
      </Badge>
    );
  }
  return (
    <Badge className="bg-rose-100 text-rose-800 hover:bg-rose-100">
      <ThumbsDown className="h-3 w-3" />
      Disliked
    </Badge>
  );
}
