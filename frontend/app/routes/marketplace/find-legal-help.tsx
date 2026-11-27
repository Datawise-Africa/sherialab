/**
 * Find Legal Help — the marketplace's front door (spec §33–§37).
 *
 * Deliberately open to everyone. Spec §8 puts the sign-in prompt at *Contact*,
 * not at search: someone comparing advocates while dealing with a legal problem
 * should not hit a login wall first.
 *
 * All filter state lives in the URL, so a narrowed search is a link the visitor
 * can send to someone or come back to.
 */

import { useEffect, useState } from 'react';
import { BadgeCheck, Search, SlidersHorizontal, Users, X } from 'lucide-react';
import { Button } from '~/components/ui/button';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '~/components/ui/select';
import { Input } from '~/components/ui/input';
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '~/components/ui/empty';
import { useMarketplaceSearch } from '~/features/marketplace';
import type {
  MarketplaceSearchType,
  MarketplaceSort,
} from '~/lib/types/marketplace';
import { generateSEOTags } from '~/lib/utils/seo';
import { cn } from '~/lib/utils';

import { ActiveFilterChips, FiltersPanel } from './_components/filters-panel';
import { MarketplacePagination } from './_components/pagination';
import { ProfessionalResultCard } from './_components/professional-card';
import { refuseAdminBrowsing } from '~/lib/auth/middleware.server';

const PAGE_SIZE = 20;

const TYPE_TABS: { value: MarketplaceSearchType; label: string }[] = [
  { value: 'all', label: 'Everyone' },
  { value: 'lawyers', label: 'Advocates' },
  { value: 'firms', label: 'Law firms' },
];

const sortOptions: { value: MarketplaceSort; label: string }[] = [
  { value: 'relevance', label: 'Most relevant' },
  { value: 'rating', label: 'Highest rated' },
  { value: 'reviews', label: 'Most reviewed' },
  { value: 'experience', label: 'Most experienced' },
  { value: 'newest', label: 'Recently joined' },
];

export function meta() {
  return generateSEOTags({
    title: 'Find a Lawyer or Law Firm in Kenya',
    description:
      'Search verified advocates and law firms across Kenya by practice area, county and language. Free to browse and contact.',
    url: '/find-legal-help',
    keywords: 'find a lawyer Kenya, law firms Kenya, legal help, advocates',
  });
}

export default function FindLegalHelp() {
  const {
    filters,
    update,
    toggleArrayFilter,
    clearAll,
    activeFilterCount,
    searchQuery,
  } = useMarketplaceSearch();

  // Local mirror so typing stays responsive; the URL is written on submit
  // rather than per keystroke, which would flood history and refetch constantly.
  const [queryDraft, setQueryDraft] = useState(filters.q);
  const [isFilterDrawerOpen, setIsFilterDrawerOpen] = useState(false);

  // Keeps the box in step when the URL changes from elsewhere — a chip removal,
  // the back button, or a link someone pasted in.
  useEffect(() => {
    setQueryDraft(filters.q);
  }, [filters.q]);

  const results = searchQuery.data?.results ?? [];
  const total = searchQuery.data?.count ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const isLoading = searchQuery.isLoading;
  const isRefreshing = searchQuery.isFetching && !searchQuery.isLoading;

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    update({ q: queryDraft.trim() });
  };

  return (
    <div className="min-h-screen bg-brand-50/40">
      {/* ── Hero + search ──────────────────────────────────────────────── */}
      <section className="border-b border-brand-800/10 bg-brand-950">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:px-8">
          <h1 className="max-w-2xl text-3xl font-light tracking-tight text-brand-50 sm:text-4xl">
            Find the right{' '}
            <span className="font-normal text-gold-300">legal help</span>
          </h1>
          <p className="mt-3 max-w-xl text-sm text-brand-100/70 sm:text-base">
            Search verified advocates and law firms across Kenya. Browsing is
            free — you only sign in when you are ready to make contact.
          </p>

          <form onSubmit={handleSubmit} className="mt-7 max-w-3xl">
            <div className="flex flex-col gap-3 sm:flex-row">
              <div className="relative flex-1">
                <Search
                  className="pointer-events-none absolute top-1/2 left-4 h-4 w-4 -translate-y-1/2 text-brand-900/65"
                  aria-hidden
                />
                <Input
                  value={queryDraft}
                  onChange={(event) => setQueryDraft(event.target.value)}
                  placeholder="Describe your issue, or search a name — e.g. land dispute"
                  aria-label="Search advocates and law firms"
                  className="h-12 border-0 bg-white pl-11 text-base text-brand-950 placeholder:text-brand-900/65 focus-visible:ring-2 focus-visible:ring-gold-400/60"
                />
              </div>
              <Button
                type="submit"
                className="h-12 border-0 bg-gold-400 px-8 text-brand-950 shadow-lg shadow-brand-950/20 transition-all duration-300 hover:bg-gold-300"
              >
                Search
              </Button>
            </div>
          </form>

          {/* Result-type tabs */}
          <div className="mt-6 flex flex-wrap gap-2">
            {TYPE_TABS.map((tab) => (
              <button
                key={tab.value}
                type="button"
                onClick={() => update({ type: tab.value })}
                className={cn(
                  'rounded-full border px-4 py-1.5 text-sm transition-all duration-300',
                  filters.type === tab.value
                    ? 'border-gold-400/40 bg-gold-400/15 font-medium text-gold-200'
                    : 'border-brand-200/15 text-brand-100/70 hover:border-brand-200/30 hover:text-brand-50'
                )}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* ── Results ────────────────────────────────────────────────────── */}
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-8 lg:flex-row">
          {/* Desktop filters */}
          <aside className="hidden w-72 shrink-0 lg:block">
            <div className="sticky top-24">
              <FiltersPanel
                filters={filters}
                activeFilterCount={activeFilterCount}
                onToggle={toggleArrayFilter}
                onUpdate={update}
                onClear={clearAll}
              />
            </div>
          </aside>

          <div className="min-w-0 flex-1">
            {/* Toolbar */}
            <div className="flex flex-wrap items-center justify-between gap-3 pb-5">
              <p className="text-sm text-brand-900/65" aria-live="polite">
                {isLoading ? (
                  'Searching…'
                ) : (
                  <>
                    <span className="font-medium text-brand-950">{total}</span>{' '}
                    {total === 1 ? 'result' : 'results'}
                    {isRefreshing && (
                      <span className="ml-2 text-brand-900/65">updating…</span>
                    )}
                  </>
                )}
              </p>

              {/* Badges appeared on some cards and not others with nothing on
                  the page saying what earns one, so their absence read as a
                  judgement rather than as a pending check (PS9). */}
              <p className="order-last w-full text-xs text-brand-900/65">
                <BadgeCheck
                  className="mr-1 inline h-3.5 w-3.5 align-[-2px] text-brand-700"
                  aria-hidden
                />
                <strong className="font-medium text-brand-900">Verified</strong>{' '}
                means we checked the practising number or KRA PIN against the
                register. Advocates without it are still practising — their
                check is pending or was not requested.
              </p>

              <div className="flex items-center gap-2">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setIsFilterDrawerOpen(true)}
                  className="border border-brand-800/10 text-brand-900/70 lg:hidden"
                >
                  <SlidersHorizontal className="mr-1.5 h-3.5 w-3.5" />
                  Filters
                  {activeFilterCount > 0 && (
                    <span className="ml-1.5 rounded-full bg-brand-500/20 px-1.5 text-[11px]">
                      {activeFilterCount}
                    </span>
                  )}
                </Button>

                <div className="flex items-center gap-2">
                  <span className="hidden text-sm text-brand-900/70 sm:inline">
                    Sort
                  </span>
                  {/* The repo already ships a Radix Select; this was the one
                      place still rendering a native control, which is why the
                      sort read as a different design system to everything
                      around it. */}
                  <Select
                    value={filters.sort}
                    onValueChange={(value) =>
                      update({ sort: value as MarketplaceSort })
                    }
                  >
                    <SelectTrigger
                      size="sm"
                      aria-label="Sort results"
                      className="w-[11rem] border-brand-900/15 bg-white"
                    >
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {sortOptions.map((option) => (
                        <SelectItem key={option.value} value={option.value}>
                          {option.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </div>

            {activeFilterCount > 0 && (
              <div className="pb-5">
                <ActiveFilterChips
                  filters={filters}
                  onToggle={toggleArrayFilter}
                  onUpdate={update}
                />
              </div>
            )}

            {/* Result list */}
            {isLoading ? (
              <div className="space-y-4">
                {[0, 1, 2, 3].map((key) => (
                  <div
                    key={key}
                    className="h-36 animate-pulse rounded-xl border border-brand-800/10 bg-white/50"
                  />
                ))}
              </div>
            ) : searchQuery.isError ? (
              <Empty className="rounded-2xl border border-brand-800/10 bg-white/60">
                <EmptyHeader>
                  <EmptyMedia variant="icon">
                    <X className="h-5 w-5" />
                  </EmptyMedia>
                  <EmptyTitle>We could not load results</EmptyTitle>
                  <EmptyDescription>
                    Something went wrong reaching the marketplace. Check your
                    connection and try again.
                  </EmptyDescription>
                </EmptyHeader>
                <Button
                  variant="ghost"
                  onClick={() => searchQuery.refetch()}
                  className="border border-brand-800/10"
                >
                  Try again
                </Button>
              </Empty>
            ) : results.length === 0 ? (
              <Empty className="rounded-2xl border border-brand-800/10 bg-white/60">
                <EmptyHeader>
                  <EmptyMedia variant="icon">
                    <Users className="h-5 w-5" />
                  </EmptyMedia>
                  {/* Same split as the directory: filters you set, versus a
                      marketplace with nobody in it yet. */}
                  <EmptyTitle>
                    {activeFilterCount > 0
                      ? 'No one matches these filters'
                      : 'No advocates are listed yet'}
                  </EmptyTitle>
                  <EmptyDescription>
                    {activeFilterCount > 0
                      ? 'Try removing a filter, or widening your search to the whole country.'
                      : 'The marketplace is new. Advocates appear here once their practising certificate has been verified.'}
                  </EmptyDescription>
                </EmptyHeader>
                {activeFilterCount > 0 && (
                  <Button
                    variant="ghost"
                    onClick={clearAll}
                    className="border border-brand-800/10"
                  >
                    Clear filters
                  </Button>
                )}
              </Empty>
            ) : (
              <div className="space-y-4">
                {results.map((item, index) => (
                  <ProfessionalResultCard
                    key={`${item.type}-${item.id}`}
                    item={item}
                    index={index}
                  />
                ))}
              </div>
            )}

            <MarketplacePagination
              page={filters.page}
              totalPages={totalPages}
              isLoading={searchQuery.isFetching}
              onPageChange={(page) => {
                update({ page });
                globalThis.window?.scrollTo({ top: 0, behavior: 'smooth' });
              }}
            />
          </div>
        </div>
      </div>

      {/* ── Mobile filter drawer ───────────────────────────────────────── */}
      {isFilterDrawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            aria-label="Close filters"
            onClick={() => setIsFilterDrawerOpen(false)}
            className="absolute inset-0 bg-brand-950/50 backdrop-blur-sm"
          />
          <div className="absolute inset-y-0 right-0 w-full max-w-sm overflow-y-auto bg-brand-50 p-4 shadow-2xl animate-in slide-in-from-right duration-300">
            <div className="flex items-center justify-between pb-3">
              <h2 className="text-base font-medium text-brand-950">Filters</h2>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setIsFilterDrawerOpen(false)}
                className="h-8 w-8 p-0"
              >
                <X className="h-4 w-4" />
                <span className="sr-only">Close</span>
              </Button>
            </div>

            <FiltersPanel
              filters={filters}
              activeFilterCount={activeFilterCount}
              onToggle={toggleArrayFilter}
              onUpdate={update}
              onClear={clearAll}
            />

            <Button
              onClick={() => setIsFilterDrawerOpen(false)}
              className="mt-4 w-full bg-brand-800 text-brand-50 hover:bg-brand-800/90"
            >
              Show {total} {total === 1 ? 'result' : 'results'}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

/**
 * Public, except to an administrator — see `refuseAdminBrowsing`.
 */
export const middleware = [refuseAdminBrowsing];
