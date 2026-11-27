/**
 * Type-locked directories: `/lawyers` and `/firms`.
 *
 * Same machinery as Find Legal Help with the result type pinned, so these read
 * as browsable indexes ("all the advocates") rather than a search someone has
 * to configure. They also give search engines two crawlable entry points, which
 * one JS-filtered page would not.
 */

import { useEffect, useState } from 'react';
import { Search, SlidersHorizontal, Users, X } from 'lucide-react';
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
import { cn } from '~/lib/utils';

import { ActiveFilterChips, FiltersPanel } from './_components/filters-panel';
import { MarketplacePagination } from './_components/pagination';
import { ProfessionalResultCard } from './_components/professional-card';

const PAGE_SIZE = 20;

const sortOptions: { value: MarketplaceSort; label: string }[] = [
  { value: 'relevance', label: 'Most relevant' },
  { value: 'rating', label: 'Highest rated' },
  { value: 'reviews', label: 'Most reviewed' },
  { value: 'experience', label: 'Most experienced' },
  { value: 'newest', label: 'Recently joined' },
];

interface DirectoryPageProps {
  type: Extract<MarketplaceSearchType, 'lawyers' | 'firms'>;
  title: string;
  subtitle: string;
  searchPlaceholder: string;
}

export function DirectoryPage({
  type,
  title,
  subtitle,
  searchPlaceholder,
}: Readonly<DirectoryPageProps>) {
  const {
    filters,
    update,
    toggleArrayFilter,
    clearAll,
    activeFilterCount,
    searchQuery,
  } = useMarketplaceSearch({ forcedType: type });

  const [queryDraft, setQueryDraft] = useState(filters.q);
  const [isFilterDrawerOpen, setIsFilterDrawerOpen] = useState(false);

  useEffect(() => {
    setQueryDraft(filters.q);
  }, [filters.q]);

  const results = searchQuery.data?.results ?? [];
  const total = searchQuery.data?.count ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const noun = type === 'lawyers' ? 'advocate' : 'firm';

  return (
    <div className="min-h-screen bg-brand-50/40">
      <section className="border-b border-brand-800/10 bg-brand-950">
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
          <h1 className="text-2xl font-light tracking-tight text-brand-50 sm:text-3xl">
            {title}
          </h1>
          <p className="mt-2 max-w-xl text-sm text-brand-100/70">{subtitle}</p>

          <form
            onSubmit={(event) => {
              event.preventDefault();
              update({ q: queryDraft.trim() });
            }}
            className="mt-6 max-w-2xl"
          >
            <div className="relative">
              <Search
                className="pointer-events-none absolute top-1/2 left-4 h-4 w-4 -translate-y-1/2 text-brand-900/65"
                aria-hidden
              />
              <Input
                value={queryDraft}
                onChange={(event) => setQueryDraft(event.target.value)}
                placeholder={searchPlaceholder}
                aria-label={`Search ${noun}s`}
                className="h-11 border-0 bg-white pl-11 text-brand-950 placeholder:text-brand-900/65 focus-visible:ring-2 focus-visible:ring-gold-400/60"
              />
            </div>
          </form>
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-8 lg:flex-row">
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
            <div className="flex flex-wrap items-center justify-between gap-3 pb-5">
              <p className="text-sm text-brand-900/65" aria-live="polite">
                {searchQuery.isLoading ? (
                  'Loading…'
                ) : (
                  <>
                    <span className="font-medium text-brand-950">{total}</span>{' '}
                    {total === 1 ? noun : `${noun}s`}
                  </>
                )}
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

            {searchQuery.isLoading ? (
              <div className="space-y-4">
                {[0, 1, 2, 3].map((key) => (
                  <div
                    key={key}
                    className="h-36 animate-pulse rounded-xl border border-brand-800/10 bg-white/50"
                  />
                ))}
              </div>
            ) : results.length === 0 ? (
              <Empty className="rounded-2xl border border-brand-800/10 bg-white/60">
                <EmptyHeader>
                  <EmptyMedia variant="icon">
                    <Users className="h-5 w-5" />
                  </EmptyMedia>
                  {/* Blaming filters nobody set reads as a broken page. With
                      none applied this list is empty because nothing is listed
                      yet, which is a different sentence. */}
                  <EmptyTitle>
                    {activeFilterCount > 0
                      ? `No ${noun}s match these filters`
                      : `No ${noun}s are listed yet`}
                  </EmptyTitle>
                  <EmptyDescription>
                    {activeFilterCount > 0
                      ? 'Try removing a filter, or widening the county you are searching.'
                      : 'The marketplace is new. Profiles appear here once their practising certificate has been verified.'}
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

      {isFilterDrawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            aria-label="Close filters"
            onClick={() => setIsFilterDrawerOpen(false)}
            className={cn('absolute inset-0 bg-brand-950/50 backdrop-blur-sm')}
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
              Show {total} {total === 1 ? noun : `${noun}s`}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
