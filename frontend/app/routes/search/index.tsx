import { useEffect, useMemo, useState } from 'react';
import {
  BookOpenCheck,
  ChevronLeft,
  ChevronRight,
  Filter,
  Loader2,
  Search,
  Sparkles,
} from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Sheet, SheetContent, SheetTitle } from '~/components/ui/sheet';
import { useAuthStore } from '~/features/auth';
import {
  useLegalSearch,
  useResearchProject,
  useResearchProjects,
  useSaveResearchItem,
  useSaveResearchSearch,
} from '~/features/research';
import type {
  LegalSearchParams,
  LegalSearchResult,
  LegalSourceType,
  ResearchProject,
  ResearchSort,
} from '~/lib/types/research';
import { generateSEOTags } from '~/lib/utils/seo';
import { toastUtils } from '~/lib/utils/toast';
import { LegalResultCard } from './_components/legal-result-card';
import { ResearchFilters } from './_components/research-filters';
import { ResearchSidebar } from './_components/research-sidebar';
import { SourceReader } from './_components/source-reader';

export function meta() {
  return generateSEOTags({
    title: 'Legal Research — Sheria Lab',
    description:
      'Search Kenyan case law, the Constitution and legislation, then analyse selected authorities with Sheria Lab.',
  });
}

const PAGE_SIZE = 20;
const ALL_SOURCES: LegalSourceType[] = ['case', 'constitution', 'legislation'];

function useDebounced<T>(value: T, delay: number) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delay);
    return () => window.clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

export default function LegalResearchPage() {
  const authenticated = useAuthStore((state) => state.isAuthenticated);
  const [query, setQuery] = useState('');
  const debouncedQuery = useDebounced(query.trim(), 250);
  const [params, setParams] = useState<LegalSearchParams>({
    source_types: ALL_SOURCES,
    page: 1,
    page_size: PAGE_SIZE,
    sort: 'relevance',
    current_only: true,
  });
  const [selected, setSelected] = useState<Record<string, LegalSearchResult>>(
    {}
  );
  const [readerSource, setReaderSource] = useState<LegalSearchResult | null>(
    null
  );
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);

  const searchParams = useMemo(
    () => ({ ...params, q: debouncedQuery || undefined }),
    [params, debouncedQuery]
  );
  const search = useLegalSearch(searchParams);
  const projects = useResearchProjects(authenticated);
  const project = useResearchProject(activeProjectId, authenticated);
  const saveItem = useSaveResearchItem();
  const saveSearch = useSaveResearchSearch();

  useEffect(() => {
    if (!activeProjectId && projects.data?.[0]) {
      setActiveProjectId(projects.data[0].id);
    }
  }, [activeProjectId, projects.data]);

  const updateParams = (patch: Partial<LegalSearchParams>) =>
    setParams((current) => ({ ...current, ...patch, page: 1 }));

  const setSource = (source: 'all' | LegalSourceType) => {
    updateParams({ source_types: source === 'all' ? ALL_SOURCES : [source] });
  };

  const activeSource =
    params.source_types?.length === 1 ? params.source_types[0] : 'all';
  const selectedList = Object.values(selected);
  const activeProject =
    project.data ??
    projects.data?.find((item) => item.id === activeProjectId) ??
    null;
  const savedKeys = new Set(
    (activeProject?.items ?? []).map(
      (item) => `${item.source_type}:${item.source_id}`
    )
  );

  const toggleSelected = (result: LegalSearchResult) => {
    const key = `${result.source_type}:${result.id}`;
    setSelected((current) => {
      const next = { ...current };
      if (next[key]) delete next[key];
      else next[key] = result;
      return next;
    });
  };

  const saveResult = (result: LegalSearchResult) => {
    if (!activeProjectId) {
      toastUtils.info(
        'Choose a research project',
        'Create or select a project before saving an authority.'
      );
      return;
    }
    saveItem.mutate(
      { projectId: activeProjectId, source: result },
      {
        onSuccess: () => toastUtils.success('Authority saved to project'),
        onError: () => toastUtils.error('Could not save this authority'),
      }
    );
  };

  const saveCurrentSearch = () => {
    if (!activeProjectId) {
      toastUtils.info('Choose a research project first');
      return;
    }
    saveSearch.mutate(
      {
        projectId: activeProjectId,
        name: query.trim() || 'Filtered legal research',
        params: searchParams,
      },
      {
        onSuccess: () =>
          toastUtils.success(
            'Search saved',
            'The query and filters can be reproduced from this project.'
          ),
        onError: () => toastUtils.error('Could not save this search'),
      }
    );
  };

  const resetFilters = () =>
    setParams({
      source_types: params.source_types,
      page: 1,
      page_size: PAGE_SIZE,
      sort: params.sort,
      current_only: true,
    });

  const loadSavedSearch = (
    saved: ResearchProject['saved_searches'][number]
  ) => {
    const restored = saved.filters as LegalSearchParams;
    setQuery(saved.query);
    setParams({
      ...restored,
      source_types: saved.source_types.length
        ? saved.source_types
        : ALL_SOURCES,
      page: 1,
      page_size: PAGE_SIZE,
    });
    toastUtils.success('Saved search restored');
  };

  const tabs: Array<{ value: 'all' | LegalSourceType; label: string }> = [
    { value: 'all', label: 'All sources' },
    { value: 'case', label: 'Cases' },
    { value: 'legislation', label: 'Legislation' },
    { value: 'constitution', label: 'Constitution' },
  ];

  return (
    <div className="min-h-screen bg-brand-50 text-brand-950">
      <section className="border-b border-brand-800/10 bg-brand-950 px-4 py-8 text-white sm:px-6 lg:px-8">
        <div className="mx-auto max-w-[1600px]">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-gold-300">
            <BookOpenCheck className="h-4 w-4" /> Source-grounded research
          </div>
          <h1 className="mt-2 text-3xl font-light sm:text-4xl">
            Kenyan legal{' '}
            <span className="font-bold text-gold-400">research workspace</span>
          </h1>
          <p className="mt-2 max-w-3xl text-sm text-brand-100/70">
            Find primary law, inspect the exact text, build an authority set and
            ask Sheria Lab to analyse only the law you select.
          </p>
          <div className="relative mt-6 max-w-4xl">
            <Search className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-brand-900/40" />
            <input
              type="search"
              value={query}
              onChange={(event) => {
                setQuery(event.target.value);
                setParams((current) => ({ ...current, page: 1 }));
              }}
              placeholder="Search a legal issue or exact reference — e.g. “Order 42 rule 6” or “[2025] KESC 12”"
              className="h-14 w-full rounded-2xl border border-white/10 bg-white pl-12 pr-4 text-base text-brand-950 shadow-xl outline-none placeholder:text-brand-900/45 focus:border-gold-400 focus:ring-4 focus:ring-gold-400/20"
            />
          </div>
        </div>
      </section>

      <div className="sticky top-16 z-20 border-b border-brand-900/10 bg-white/95 backdrop-blur lg:top-20">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between gap-3 overflow-x-auto px-4 py-3 sm:px-6 lg:px-8">
          <div className="flex gap-1 rounded-xl bg-brand-50 p-1">
            {tabs.map((tab) => {
              const count =
                tab.value === activeSource || activeSource === 'all'
                  ? tab.value === 'all'
                    ? search.data?.pagination.total
                    : search.data?.source_counts[tab.value]
                  : undefined;
              return (
                <button
                  key={tab.value}
                  type="button"
                  onClick={() => setSource(tab.value)}
                  className={`whitespace-nowrap rounded-lg px-3 py-2 text-sm font-semibold ${
                    activeSource === tab.value
                      ? 'bg-white text-brand-950 shadow-sm'
                      : 'text-brand-900/60 hover:text-brand-950'
                  }`}
                >
                  {tab.label}
                  {typeof count === 'number'
                    ? ` ${count.toLocaleString()}`
                    : ''}
                </button>
              );
            })}
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <select
              value={params.sort}
              onChange={(event) =>
                updateParams({ sort: event.target.value as ResearchSort })
              }
              aria-label="Sort results"
              className="h-9 rounded-lg border border-brand-900/15 bg-white px-2 text-sm"
            >
              <option value="relevance">Most relevant</option>
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
            </select>
            {authenticated && (
              <Button
                size="sm"
                variant="outline"
                onClick={saveCurrentSearch}
                disabled={saveSearch.isPending}
              >
                Save search
              </Button>
            )}
            <Button
              size="sm"
              variant="outline"
              onClick={() => setFiltersOpen(true)}
              className="lg:hidden"
            >
              <Filter className="mr-1 h-4 w-4" /> Filters
            </Button>
          </div>
        </div>
      </div>

      <main className="mx-auto grid max-w-[1600px] gap-5 px-4 py-6 sm:px-6 lg:grid-cols-[260px_minmax(0,1fr)_330px] lg:px-8">
        <div className="hidden lg:block">
          <ResearchFilters
            params={params}
            facets={search.data?.facets}
            onChange={updateParams}
            onReset={resetFilters}
          />
        </div>

        <section className="min-w-0">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div aria-live="polite">
              {search.isFetching ? (
                <p className="flex items-center gap-2 text-sm text-brand-900/65">
                  <Loader2 className="h-4 w-4 animate-spin" /> Searching
                  authoritative sources…
                </p>
              ) : search.data ? (
                <p className="text-sm text-brand-900/65">
                  <strong className="text-brand-950">
                    {search.data.pagination.total.toLocaleString()}
                  </strong>{' '}
                  results · {search.data.latency_ms.toLocaleString()} ms
                  {search.data.query_interpretation.locator && (
                    <span className="ml-2 rounded-full bg-gold-100 px-2 py-1 text-xs text-brand-900">
                      Recognised {search.data.query_interpretation.locator}
                    </span>
                  )}
                </p>
              ) : null}
            </div>
            {selectedList.length > 0 && (
              <p className="flex items-center gap-1 rounded-full bg-brand-950 px-3 py-1.5 text-xs font-semibold text-white">
                <Sparkles className="h-3.5 w-3.5 text-gold-400" />{' '}
                {selectedList.length} selected for analysis
              </p>
            )}
          </div>

          {search.isError ? (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
              Search could not be completed. Check the connection and try again;
              any saved research remains available.
            </div>
          ) : search.isLoading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((item) => (
                <div
                  key={item}
                  className="h-48 animate-pulse rounded-2xl bg-white"
                />
              ))}
            </div>
          ) : search.data?.results.length ? (
            <div className="space-y-3">
              {search.data.is_fuzzy && (
                <p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
                  No exact case-name match was found; similarly spelled case
                  names are included and clearly labelled by source.
                </p>
              )}
              {search.data.results.map((result) => {
                const key = `${result.source_type}:${result.id}`;
                return (
                  <LegalResultCard
                    key={key}
                    result={result}
                    selected={Boolean(selected[key])}
                    saved={savedKeys.has(key)}
                    canSave={authenticated && Boolean(activeProjectId)}
                    onSelect={toggleSelected}
                    onOpen={setReaderSource}
                    onSave={saveResult}
                  />
                );
              })}
              <div className="flex items-center justify-center gap-3 py-4">
                <Button
                  variant="outline"
                  disabled={(params.page ?? 1) <= 1 || search.isFetching}
                  onClick={() =>
                    setParams((current) => ({
                      ...current,
                      page: Math.max(1, (current.page ?? 1) - 1),
                    }))
                  }
                >
                  <ChevronLeft className="mr-1 h-4 w-4" /> Previous
                </Button>
                <span className="text-sm text-brand-900/60">
                  Page {search.data.pagination.page} of{' '}
                  {search.data.pagination.total_pages}
                </span>
                <Button
                  variant="outline"
                  disabled={
                    (params.page ?? 1) >= search.data.pagination.total_pages ||
                    search.isFetching
                  }
                  onClick={() =>
                    setParams((current) => ({
                      ...current,
                      page: (current.page ?? 1) + 1,
                    }))
                  }
                >
                  Next <ChevronRight className="ml-1 h-4 w-4" />
                </Button>
              </div>
            </div>
          ) : (
            <div className="rounded-2xl border border-brand-900/10 bg-white p-10 text-center">
              <Search className="mx-auto h-8 w-8 text-brand-900/25" />
              <h2 className="mt-3 text-lg font-semibold">
                No legal sources matched
              </h2>
              <p className="mt-2 text-sm text-brand-900/60">
                Try a broader concept, an exact citation, or remove a
                source-specific filter.
              </p>
            </div>
          )}
        </section>

        <ResearchSidebar
          authenticated={authenticated}
          projects={projects.data ?? []}
          activeProject={activeProject}
          activeProjectId={activeProjectId}
          selected={selectedList}
          onProjectChange={setActiveProjectId}
          onLoadSearch={loadSavedSearch}
        />
      </main>

      <Sheet open={filtersOpen} onOpenChange={setFiltersOpen}>
        <SheetContent
          side="left"
          className="w-[90vw] overflow-y-auto p-4 sm:max-w-sm"
        >
          <SheetTitle className="mb-4">Research filters</SheetTitle>
          <ResearchFilters
            params={params}
            facets={search.data?.facets}
            onChange={updateParams}
            onReset={resetFilters}
          />
        </SheetContent>
      </Sheet>
      <SourceReader
        source={readerSource}
        onClose={() => setReaderSource(null)}
      />
    </div>
  );
}
