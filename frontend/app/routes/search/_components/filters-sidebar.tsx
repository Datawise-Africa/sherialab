import { useMemo } from 'react';
import {
  Search,
  ChevronDown,
  ChevronUp,
  X,
  Building,
  Tag,
  User,
  Filter,
  Scale,
  Gavel,
  BookOpen,
  ChevronRight,
  FileText,
  Calendar,
  CheckCircle2,
  Layers,
} from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Input } from '~/components/ui/input';
import { Badge } from '~/components/ui/badge';
import { Picker } from '~/components/ui/picker';
import { Slider } from '~/components/ui/slider';
import { Sheet, SheetContent, SheetTitle } from '~/components/ui/sheet';
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from '~/components/ui/collapsible';
import type {
  FacetValue,
  SearchFacets,
  SearchFiltersResponse,
  YearFacet,
} from '~/lib/types/search';
import type { ArrayFilterKey } from '~/features/search/use-search-filters';
import type { DashboardStats } from './types';

const CURRENT_YEAR = new Date().getFullYear();
const DEFAULT_MIN_YEAR = 1990;

export type SectionKey = ArrayFilterKey | 'years';

interface SectionDef {
  key: ArrayFilterKey;
  label: string;
  hint?: string;
  icon: typeof Building;
}

/**
 * Filter section order is intentional — most useful for narrowing first.
 * Category and Legal Domain are kept adjacent but visually distinct so users
 * can see they're independent dimensions.
 */
const SECTIONS: SectionDef[] = [
  {
    key: 'categories',
    label: 'Category',
    hint: 'Type of decision (Judgment, Ruling, Order…)',
    icon: Layers,
  },
  {
    key: 'legal_domains',
    label: 'Legal Domain',
    hint: 'Area of law (Civil, Criminal, Constitutional…)',
    icon: Tag,
  },
  {
    key: 'outcomes',
    label: 'Outcome',
    hint: 'How the matter was resolved',
    icon: CheckCircle2,
  },
  { key: 'courts', label: 'Court Level', icon: Building },
  { key: 'judges', label: 'Judge', icon: User },
];

interface FiltersSidebarProps {
  filterState: { search: string };
  setSearchQuery: (query: string) => void;
  clearAll: () => void;
  handleQuickPick: (legalDomain: string) => void;
  dashboardStats: DashboardStats | null;
  hasSearched: boolean;
  selectedCourts: string[];
  selectedJudges: string[];
  selectedCategories: string[];
  selectedLegalDomains: string[];
  selectedOutcomes: string[];
  selectedYears: number[];
  expandedSections: Record<SectionKey, boolean>;
  setExpandedSections: React.Dispatch<
    React.SetStateAction<Record<SectionKey, boolean>>
  >;
  availableFilters: SearchFiltersResponse;
  facets: SearchFacets;
  setArrayFilter: (key: ArrayFilterKey, values: ReadonlyArray<string>) => void;
  removeArrayFilterValue: (key: ArrayFilterKey, value: string) => void;
  toggleYear: (year: number, checked: boolean) => void;
  yearRange: [number, number];
  setYearRange: (range: [number, number]) => void;
  clearYears: () => void;
  isWideScreen: boolean;
  showFilters: boolean;
  setShowFilters: (show: boolean) => void;
}

export function FiltersSidebar({
  filterState,
  setSearchQuery,
  clearAll,
  handleQuickPick,
  dashboardStats,
  hasSearched,
  selectedCourts,
  selectedJudges,
  selectedCategories,
  selectedLegalDomains,
  selectedOutcomes,
  selectedYears,
  expandedSections,
  setExpandedSections,
  availableFilters,
  facets,
  setArrayFilter,
  removeArrayFilterValue,
  toggleYear,
  yearRange,
  setYearRange,
  clearYears,
  isWideScreen,
  showFilters,
  setShowFilters,
}: Readonly<FiltersSidebarProps>) {
  const selectedMap: Record<ArrayFilterKey, string[]> = {
    courts: selectedCourts,
    categories: selectedCategories,
    legal_domains: selectedLegalDomains,
    outcomes: selectedOutcomes,
    judges: selectedJudges,
  };

  /**
   * Merge the global filter list with the active-search facet counts so each
   * option shows a live, narrowed count when the user has search criteria.
   */
  const getOptions = (key: ArrayFilterKey): FacetValue[] => {
    const base = availableFilters[key] ?? [];
    const live = facets[key];
    if (!live || live.length === 0) return base;
    const liveByValue = new Map<string, number>();
    for (const item of live) {
      liveByValue.set(item.value.toLowerCase(), item.count);
    }
    return base.map((opt) => ({
      value: opt.value,
      count: liveByValue.get(opt.value.toLowerCase()) ?? opt.count,
    }));
  };

  // Year facet sorted desc; falls back to global filter list when no live counts
  const yearOptions: YearFacet[] = useMemo(() => {
    const live = facets.years;
    if (live && live.length > 0) {
      return [...live].sort((a, b) => b.value - a.value);
    }
    return [...(availableFilters.years ?? [])].sort(
      (a, b) => b.value - a.value
    );
  }, [facets.years, availableFilters.years]);

  const minAvailableYear =
    yearOptions.length > 0
      ? Math.min(...yearOptions.map((y) => y.value))
      : DEFAULT_MIN_YEAR;
  const maxAvailableYear =
    yearOptions.length > 0
      ? Math.max(...yearOptions.map((y) => y.value))
      : CURRENT_YEAR;

  const totalActiveFilters =
    selectedCourts.length +
    selectedJudges.length +
    selectedCategories.length +
    selectedLegalDomains.length +
    selectedOutcomes.length +
    selectedYears.length;

  const hasActiveYearRange =
    yearRange[0] !== DEFAULT_MIN_YEAR || yearRange[1] !== CURRENT_YEAR;

  const panel = (
    <>
      <div className="border-b border-brand-900/10 bg-white px-5 py-5">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-brand-900/70">
              Research
            </p>
            <h3 className="text-xl font-semibold text-brand-950">
              Legal Search
            </h3>
          </div>
          <div className="flex items-center gap-2">
            {!isWideScreen && (
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={() => setShowFilters(false)}
                className="size-8 text-brand-900/70 hover:bg-brand-50 hover:text-brand-950"
                aria-label="Close filters"
              >
                <X className="h-4 w-4" />
              </Button>
            )}
            <div className="flex items-center gap-1.5 rounded-full border border-brand-900/10 bg-brand-50 px-2.5 py-1 text-xs font-medium text-brand-900/65">
              <Filter className="h-3 w-3" />
              <span>{totalActiveFilters}</span>
            </div>
          </div>
        </div>

        {/* Search input */}
        <div className="group relative mt-5">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-brand-900/30 transition-colors duration-300 group-focus-within:text-brand-700" />
          <Input
            placeholder="Search cases, statutes, judgments..."
            value={filterState.search ?? ''}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="h-10 border-brand-900/15 bg-white pl-10 text-brand-950 shadow-none placeholder:text-brand-900/65 focus-visible:border-brand-500/40 focus-visible:ring-brand-500/15"
          />
        </div>

        {/* Action Buttons */}
        <div className="mt-3 flex gap-2">
          <Button className="h-10 flex-1 bg-brand-700 text-white shadow-sm shadow-brand-950/10 hover:bg-brand-800">
            <Search className="h-4 w-4" />
            Search
          </Button>
          <Button
            variant="outline"
            onClick={clearAll}
            className="h-10 border-brand-900/15 bg-white px-4 text-brand-900/70 shadow-none hover:bg-brand-50 hover:text-brand-950"
          >
            Clear
          </Button>
        </div>
      </div>

      <div className="filter-sidebar-scroll flex-1 space-y-6 overflow-y-auto overscroll-contain px-5 py-5">
        {/* Quick Picks. Two axes, and they were rendered as one four-up grid:
              Criminal and Civil are areas of law, Appeals and Orders are kinds
              of document, so "Orders — 22" read as a fourth area of law that
              nobody could place (S3). Split and labelled. */}
        <div className="space-y-3">
          <h4 className="text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-900/70">
            Quick Picks
          </h4>
          <p className="text-[11px] font-medium text-brand-900/65">
            Area of law
          </p>
          <div className="grid grid-cols-2 gap-2">
            {[
              {
                name: 'Criminal',
                icon: Gavel,
                count: dashboardStats?.criminalCases,
              },
              {
                name: 'Civil',
                icon: Scale,
                count: dashboardStats?.civilCases,
              },
            ]
              .filter((quick) => (quick.count || 0) > 0)
              .map((quick) => (
                <Button
                  key={quick.name}
                  variant="ghost"
                  onClick={() => handleQuickPick(quick.name)}
                  className="h-auto items-start rounded-lg border border-brand-900/10 bg-white px-3 py-3 text-left shadow-sm shadow-brand-950/[0.03] transition-colors hover:border-brand-500/30 hover:bg-brand-50"
                >
                  <div className="mb-1 flex w-full items-center">
                    <quick.icon className="mr-1.5 h-3.5 w-3.5 text-brand-700/70" />
                    <span className="truncate text-xs font-semibold text-brand-950/85">
                      {quick.name}
                    </span>
                  </div>
                  <span className="text-lg font-semibold text-brand-950">
                    {quick.count?.toLocaleString()}
                  </span>
                </Button>
              ))}
          </div>

          <p className="text-[11px] font-medium text-brand-900/65">
            Kind of ruling
          </p>
          <div className="grid grid-cols-2 gap-2">
            {[
              {
                name: 'Appeals',
                icon: BookOpen,
                count: dashboardStats?.appealsCases,
              },
              {
                name: 'Orders',
                icon: FileText,
                count: dashboardStats?.ordersCases,
              },
            ]
              .filter((quick) => (quick.count || 0) > 0)
              .map((quick) => (
                <Button
                  key={quick.name}
                  variant="ghost"
                  onClick={() => handleQuickPick(quick.name)}
                  className="h-auto items-start rounded-lg border border-brand-900/10 bg-white px-3 py-3 text-left shadow-sm shadow-brand-950/[0.03] transition-colors hover:border-brand-500/30 hover:bg-brand-50"
                >
                  <div className="mb-1 flex w-full items-center">
                    <quick.icon className="mr-1.5 h-3.5 w-3.5 text-brand-700/70" />
                    <span className="truncate text-xs font-semibold text-brand-950/85">
                      {quick.name}
                    </span>
                  </div>
                  <span className="text-lg font-semibold text-brand-950">
                    {quick.count?.toLocaleString()}
                  </span>
                </Button>
              ))}
          </div>
        </div>

        {/* The Total Cases / This Year / Active Judges block stood here and
              repeated three numbers the main panel already shows. Quick Picks
              above stay, because those counts are attached to a filter — the
              number does something (S2). */}
        {dashboardStats && !hasSearched && (
          <div className="space-y-4 animate-in fade-in duration-500">
            {/* Quick Access */}
            <div className="space-y-2">
              <h4 className="text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-900/70">
                Quick Access
              </h4>
              <div className="space-y-2">
                {dashboardStats.trendingLegalDomains.map((domain) => (
                  <button
                    key={domain.name}
                    onClick={() => handleQuickPick(domain.name)}
                    className="group flex w-full items-center justify-between rounded-lg border border-transparent p-2 text-left transition-colors hover:border-brand-900/10 hover:bg-brand-50"
                  >
                    <span className="min-w-0 truncate text-sm text-brand-900/75 group-hover:text-brand-950">
                      {domain.name}
                    </span>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-brand-900/70">
                        {domain.count}
                      </span>
                      <ChevronRight className="h-3 w-3 text-brand-700/40 group-hover:text-brand-700 transition-all duration-300 group-hover:translate-x-0.5" />
                    </div>
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Active Filter Chips */}
        {hasSearched && totalActiveFilters > 0 && (
          <div className="rounded-lg border border-brand-900/10 bg-brand-50/60 p-3">
            <div className="flex items-center justify-between">
              <h4 className="text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-900/70">
                Active Filters ({totalActiveFilters})
              </h4>
              <Button
                variant="ghost"
                size="sm"
                onClick={clearAll}
                className="h-7 px-2 text-xs text-brand-900/70 hover:bg-white/70 hover:text-brand-950"
              >
                Clear all
              </Button>
            </div>

            <div className="mt-3 flex flex-wrap gap-2">
              {SECTIONS.flatMap((section) =>
                selectedMap[section.key].map((value) => (
                  <Badge
                    key={`${section.key}-chip-${value}`}
                    variant="secondary"
                    className="max-w-full gap-1 border border-brand-900/10 bg-white px-2.5 py-1 text-brand-900 shadow-none hover:bg-white"
                  >
                    <span className="text-[10px] uppercase tracking-wider opacity-60 mr-1">
                      {section.label}
                    </span>
                    <span className="max-w-[150px] truncate">{value}</span>
                    <button
                      type="button"
                      onClick={() => removeArrayFilterValue(section.key, value)}
                      className="ml-1"
                      aria-label={`Remove ${section.label} ${value}`}
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </Badge>
                ))
              )}
              {selectedYears.map((year) => (
                <Badge
                  key={`years-chip-${year}`}
                  variant="secondary"
                  className="gap-1 border border-brand-900/10 bg-white px-2.5 py-1 text-brand-900 shadow-none hover:bg-white"
                >
                  <span className="text-[10px] uppercase tracking-wider opacity-60 mr-1">
                    Year
                  </span>
                  {year}
                  <button
                    type="button"
                    onClick={() => toggleYear(year, false)}
                    className="ml-1"
                    aria-label={`Remove year ${year}`}
                  >
                    <X className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
          </div>
        )}

        {/* ── Year of Decision (chips + range) ─────────────────────────── */}
        <Collapsible
          open={expandedSections.years}
          onOpenChange={(open) =>
            setExpandedSections((prev) => ({ ...prev, years: open }))
          }
        >
          <CollapsibleTrigger asChild>
            <Button
              variant="ghost"
              className="h-auto w-full justify-between rounded-lg border border-brand-900/10 bg-white p-3 shadow-sm shadow-brand-950/[0.03] hover:bg-brand-50"
            >
              <span className="flex min-w-0 items-center text-sm font-semibold text-brand-950">
                <Calendar className="h-4 w-4 mr-2 text-brand-700/55" />
                Year of Decision
                {(selectedYears.length > 0 || hasActiveYearRange) && (
                  <span className="ml-2 rounded-full bg-brand-100 px-2 py-0.5 text-xs text-brand-900">
                    {selectedYears.length > 0
                      ? selectedYears.length
                      : `${yearRange[0]}-${yearRange[1]}`}
                  </span>
                )}
              </span>
              {expandedSections.years ? (
                <ChevronUp className="h-4 w-4 text-brand-700/55" />
              ) : (
                <ChevronDown className="h-4 w-4 text-brand-700/55" />
              )}
            </Button>
          </CollapsibleTrigger>
          <CollapsibleContent className="mt-2 space-y-4 rounded-lg border border-brand-900/10 bg-white p-3">
            {/* Year chips */}
            <div className="flex flex-wrap gap-1.5">
              {yearOptions.slice(0, 12).map((year) => {
                const checked = selectedYears.includes(year.value);
                return (
                  <button
                    key={year.value}
                    type="button"
                    onClick={() => toggleYear(year.value, !checked)}
                    className={`px-2.5 py-1 rounded-full text-xs font-medium border transition-all duration-200 ${
                      checked
                        ? 'bg-brand-600 text-white border-brand-600'
                        : 'bg-white text-brand-900/75 border-brand-900/10 hover:border-brand-500/40 hover:bg-brand-50'
                    }`}
                  >
                    {year.value}
                    <span className="ml-1 opacity-60">
                      ({year.count.toLocaleString()})
                    </span>
                  </button>
                );
              })}
            </div>

            {/* Year range slider — disabled when discrete years are picked */}
            <div className="space-y-2">
              <div className="flex items-center justify-between px-2">
                <span className="text-xs font-medium text-brand-900/70 uppercase tracking-wider">
                  Or pick a range
                </span>
                <span
                  className={`text-xs px-2 py-1 rounded-full ${
                    selectedYears.length > 0
                      ? 'text-brand-900/65 bg-brand-500/5'
                      : 'text-brand-900/70 bg-brand-500/10'
                  }`}
                >
                  {yearRange[0]} – {yearRange[1]}
                </span>
              </div>
              <Slider
                value={yearRange}
                onValueChange={(value) =>
                  setYearRange(value as [number, number])
                }
                min={Math.min(minAvailableYear, DEFAULT_MIN_YEAR)}
                max={Math.max(maxAvailableYear, CURRENT_YEAR)}
                step={1}
                disabled={selectedYears.length > 0}
                className="[&_[role=slider]]:bg-brand-600 [&_[role=slider]]:border-brand-600"
              />
              {(hasActiveYearRange || selectedYears.length > 0) && (
                <button
                  type="button"
                  onClick={clearYears}
                  className="text-xs text-brand-700 hover:text-brand-800 underline-offset-2 hover:underline"
                >
                  Reset year filter
                </button>
              )}
            </div>
          </CollapsibleContent>
        </Collapsible>

        {/* ── Facets (Category, Legal Domain, Outcome, Court, Judge) ──
              Each was a collapsible holding its own search box and a nested
              48px-tall scroll area of checkboxes — 225 judges, nine at a time,
              inside a sidebar that also scrolls. One picker per facet: the
              trigger states the selection, typing filters, counts stay. */}
        <div className="space-y-4">
          {SECTIONS.map((section) => {
            const selected = selectedMap[section.key];
            const options = getOptions(section.key);
            return (
              <div key={section.key} className="space-y-1.5">
                <div className="flex items-center gap-2">
                  <section.icon className="h-4 w-4 shrink-0 text-brand-700/70" />
                  <span className="text-sm font-semibold text-brand-950">
                    {section.label}
                  </span>
                  {selected.length > 0 && (
                    <span className="rounded-full bg-brand-100 px-2 py-0.5 text-xs font-medium text-brand-900">
                      {selected.length}
                    </span>
                  )}
                </div>
                {section.hint && (
                  <p className="text-[11px] text-brand-900/65">
                    {section.hint}
                  </p>
                )}
                <Picker
                  multi
                  optionStyle="checkbox"
                  items={options.map((option) => ({
                    value: option.value,
                    label: option.value,
                    description: `${option.count.toLocaleString()} cases`,
                  }))}
                  value={selected}
                  onChange={(next) => setArrayFilter(section.key, next)}
                  placeholder={`Any ${section.label.toLowerCase()}`}
                  searchPlaceholder={`Search ${section.label.toLowerCase()}…`}
                  emptyMessage="No options available."
                  aria-label={section.label}
                  triggerClassName="border-brand-900/15 bg-white text-brand-950"
                />
              </div>
            );
          })}
        </div>
      </div>
    </>
  );

  // Mobile: the Sheet we already ship, rather than a hand-rolled drawer.
  // The old one was a `fixed` aside plus a backdrop button, and it cost us
  // three separate bugs — a hardcoded `top-20` that matched neither header, no
  // focus trap or Esc, and a close-on-resize that fired when the on-screen
  // keyboard opened. Sheet brings the overlay, the scroll lock, the focus trap
  // and `aria-modal` with it. The Picker's popover is deliberately rendered
  // inline rather than portaled precisely so it works inside this.
  if (!isWideScreen) {
    return (
      <Sheet open={showFilters} onOpenChange={setShowFilters}>
        <SheetContent
          side="left"
          showCloseButton={false}
          className="w-[88vw] max-w-[360px] p-0"
        >
          <SheetTitle className="sr-only">Search filters</SheetTitle>
          <div className="flex h-full flex-col">{panel}</div>
        </SheetContent>
      </Sheet>
    );
  }

  return (
    <aside className="relative z-40 h-[calc(100dvh-5rem)] w-[320px] shrink-0 overflow-hidden border-r border-brand-900/10 bg-white lg:w-[360px]">
      <div className="flex h-full flex-col">{panel}</div>
    </aside>
  );
}
