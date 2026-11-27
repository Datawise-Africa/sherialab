/**
 * Discovery filters (spec §35).
 *
 * Every option here is fetched from the taxonomy endpoints, never hard-coded:
 * practice areas, specializations, counties and languages are database records
 * that administrators change at runtime, so a shipped copy would silently drift.
 *
 * Specializations are shown only once a practice area is chosen. Presenting all
 * 56 at once is unusable, and their slugs are parent-prefixed
 * (`family-law-succession`), so they only make sense next to their area.
 */

import { useState } from 'react';
import { Check, ChevronDown, SlidersHorizontal, X } from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Checkbox } from '~/components/ui/checkbox';
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from '~/components/ui/command';
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from '~/components/ui/popover';
import { Input } from '~/components/ui/input';
import { Label } from '~/components/ui/label';
import { cn } from '~/lib/utils';
import {
  useCountiesQuery,
  useLanguagesQuery,
  usePracticeAreasQuery,
  useSpecializationsQuery,
  type ArrayFilterKey,
} from '~/features/marketplace';
import type { MarketplaceFilters, TaxonomyTerm } from '~/lib/types/marketplace';

interface FiltersPanelProps {
  filters: MarketplaceFilters;
  activeFilterCount: number;
  onToggle: (key: ArrayFilterKey, slug: string) => void;
  onUpdate: (patch: Partial<MarketplaceFilters>) => void;
  onClear: () => void;
}

/** Collapsible group. Open by default only where the choice is most common. */
function FilterSection({
  title,
  count,
  defaultOpen = false,
  children,
}: Readonly<{
  title: string;
  count?: number;
  defaultOpen?: boolean;
  children: React.ReactNode;
}>) {
  const [isOpen, setIsOpen] = useState(defaultOpen);

  return (
    <div className="border-b border-brand-800/10 py-4 last:border-b-0">
      <button
        type="button"
        onClick={() => setIsOpen((open) => !open)}
        className="flex w-full items-center justify-between text-left"
        aria-expanded={isOpen}
      >
        <span className="flex items-center gap-2 text-sm font-medium text-brand-950">
          {title}
          {count ? (
            <span className="rounded-full bg-brand-500/15 px-1.5 py-0.5 text-[11px] text-brand-800">
              {count}
            </span>
          ) : null}
        </span>
        <ChevronDown
          className={cn(
            'h-4 w-4 text-brand-900/65 transition-transform duration-200',
            isOpen && 'rotate-180'
          )}
          aria-hidden
        />
      </button>
      {isOpen && <div className="mt-3 space-y-2">{children}</div>}
    </div>
  );
}

/**
 * A searchable multi-select.
 *
 * Was a bare checkbox list with its own inner scrollbar: nineteen practice
 * areas and forty-seven counties, nine visible at a time, nested inside the
 * page's own scroll. You cannot see what you have chosen without scrolling
 * back, and you cannot find "Employment" without reading the list.
 *
 * Now the trigger states the choice ("2 selected"), the list is filtered by
 * typing, and what is chosen sits at the top of the popover.
 */
function TermPicker({
  label,
  terms,
  selected,
  filterKey,
  onToggle,
}: Readonly<{
  label: string;
  terms: TaxonomyTerm[];
  selected: string[];
  filterKey: ArrayFilterKey;
  onToggle: (key: ArrayFilterKey, slug: string) => void;
}>) {
  const [open, setOpen] = useState(false);

  const summary =
    selected.length === 0
      ? `Any ${label.toLowerCase()}`
      : selected.length === 1
        ? (terms.find((term) => term.slug === selected[0])?.name ??
          '1 selected')
        : `${selected.length} selected`;

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          role="combobox"
          aria-expanded={open}
          // `combobox` does not take its name from content, so the visible
          // summary inside is not an accessible name — without this the
          // control announces as an unnamed button.
          aria-label={label}
          className="w-full justify-between border-brand-900/15 bg-white font-normal text-brand-900 hover:bg-brand-50"
        >
          <span className="truncate">{summary}</span>
          <ChevronDown className="h-4 w-4 shrink-0 text-brand-900/65" />
        </Button>
      </PopoverTrigger>
      <PopoverContent
        className="w-[var(--radix-popover-trigger-width)] p-0"
        align="start"
      >
        <Command>
          <CommandInput placeholder={`Search ${label.toLowerCase()}…`} />
          <CommandList>
            <CommandEmpty>Nothing matches that.</CommandEmpty>
            <CommandGroup>
              {terms.map((term) => {
                const isSelected = selected.includes(term.slug);
                return (
                  <CommandItem
                    key={term.slug}
                    value={term.name}
                    onSelect={() => onToggle(filterKey, term.slug)}
                  >
                    <Checkbox checked={isSelected} className="mr-2" />
                    <span className="leading-tight">{term.name}</span>
                    {isSelected && (
                      <Check className="ml-auto h-4 w-4 text-brand-700" />
                    )}
                  </CommandItem>
                );
              })}
            </CommandGroup>
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}

/**
 * Tri-state control. "Any" is a real, selectable state, not the absence of a
 * choice — a client who has not expressed a preference about remote work must
 * not be silently filtered as though they said no.
 */
function TriStateRow({
  label,
  value,
  onChange,
}: Readonly<{
  label: string;
  value: boolean | undefined;
  onChange: (next: boolean | undefined) => void;
}>) {
  const options: { label: string; value: boolean | undefined }[] = [
    { label: 'Any', value: undefined },
    { label: 'Yes', value: true },
    { label: 'No', value: false },
  ];

  // Three plain buttons announce as "Any, button" three times over, with
  // nothing saying which is chosen or what they control. A radio group says
  // both: the group carries the question, each option its selected state.
  const groupId = `tri-${label.replaceAll(' ', '-').toLowerCase()}`;

  return (
    <div className="space-y-1.5">
      <Label id={groupId} className="text-xs text-brand-900/65">
        {label}
      </Label>
      <div role="radiogroup" aria-labelledby={groupId} className="flex gap-1">
        {options.map((option) => (
          <button
            key={String(option.value)}
            type="button"
            role="radio"
            aria-checked={value === option.value}
            onClick={() => onChange(option.value)}
            className={cn(
              'flex-1 rounded-lg border px-2 py-1.5 text-xs transition-all duration-200',
              value === option.value
                ? 'border-brand-500/30 bg-brand-500/15 font-medium text-brand-900'
                : 'border-brand-800/10 text-brand-900/65 hover:border-brand-500/20 hover:bg-brand-500/5'
            )}
          >
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}

export function FiltersPanel({
  filters,
  activeFilterCount,
  onToggle,
  onUpdate,
  onClear,
}: Readonly<FiltersPanelProps>) {
  const practiceAreasQuery = usePracticeAreasQuery();
  const countiesQuery = useCountiesQuery();
  const languagesQuery = useLanguagesQuery();

  // Only meaningful once an area is picked, so it is fetched only then.
  const firstArea = filters.practice_area[0];
  const specializationsQuery = useSpecializationsQuery(firstArea);

  const practiceAreas = practiceAreasQuery.data ?? [];
  const counties = countiesQuery.data ?? [];
  const languages = languagesQuery.data ?? [];
  const specializations = specializationsQuery.data ?? [];

  return (
    <div className="rounded-2xl border border-brand-800/10 bg-white/60 p-5">
      <div className="flex items-center justify-between pb-2">
        <h2 className="flex items-center gap-2 text-sm font-medium text-brand-950">
          <SlidersHorizontal
            className="h-4 w-4 text-brand-700/50"
            aria-hidden
          />
          Filters
        </h2>
        {activeFilterCount > 0 && (
          <Button
            variant="ghost"
            size="sm"
            onClick={onClear}
            className="h-auto px-2 py-1 text-xs text-brand-900/65 hover:bg-brand-500/10 hover:text-brand-900"
          >
            <X className="mr-1 h-3 w-3" />
            Clear ({activeFilterCount})
          </Button>
        )}
      </div>

      {/* A facet with nothing in it is not a section — the panel used to
          render "Practice area" and "County" as headings with "Nothing to
          choose from yet." underneath, on a marketplace with no data. */}
      {practiceAreas.length > 0 && (
        <FilterSection
          title="Practice area"
          count={filters.practice_area.length}
          defaultOpen
        >
          <TermPicker
            label="Practice area"
            terms={practiceAreas}
            selected={filters.practice_area}
            filterKey="practice_area"
            onToggle={onToggle}
          />
        </FilterSection>
      )}

      {firstArea && specializations.length > 0 && (
        <FilterSection
          title="Specialization"
          count={filters.specialization.length}
          defaultOpen
        >
          <TermPicker
            label="Specialization"
            terms={specializations}
            selected={filters.specialization}
            filterKey="specialization"
            onToggle={onToggle}
          />
        </FilterSection>
      )}

      {counties.length > 0 && (
        <FilterSection title="County" count={filters.county.length} defaultOpen>
          <TermPicker
            label="County"
            terms={counties}
            selected={filters.county}
            filterKey="county"
            onToggle={onToggle}
          />
        </FilterSection>
      )}

      <FilterSection title="Town or city">
        <Input
          value={filters.city}
          onChange={(event) => onUpdate({ city: event.target.value })}
          placeholder="e.g. Nakuru"
          className="h-9 border-brand-800/15 text-sm"
        />
      </FilterSection>

      {languages.length > 0 && (
        <FilterSection title="Language" count={filters.language.length}>
          <TermPicker
            label="Language"
            terms={languages}
            selected={filters.language}
            filterKey="language"
            onToggle={onToggle}
          />
        </FilterSection>
      )}

      <FilterSection title="Availability and standing" defaultOpen>
        <div className="space-y-3">
          <TriStateRow
            label="Offers remote consultations"
            value={filters.remote}
            onChange={(remote) => onUpdate({ remote })}
          />
          <TriStateRow
            label="Verified by Sheria Lab"
            value={filters.verified}
            onChange={(verified) => onUpdate({ verified })}
          />

          <div className="space-y-1.5">
            <Label id="min-rating-label" className="text-xs text-brand-900/65">
              Minimum rating
            </Label>
            <div
              role="radiogroup"
              aria-labelledby="min-rating-label"
              className="flex gap-1"
            >
              {[undefined, 3, 4, 4.5].map((rating) => (
                <button
                  key={String(rating)}
                  type="button"
                  role="radio"
                  aria-checked={filters.min_rating === rating}
                  // "4.5+" alone does not say what it is a rating of.
                  aria-label={
                    rating === undefined
                      ? 'Any rating'
                      : `${rating} stars and above`
                  }
                  onClick={() => onUpdate({ min_rating: rating })}
                  className={cn(
                    'flex-1 rounded-lg border px-2 py-1.5 text-xs transition-all duration-200',
                    filters.min_rating === rating
                      ? 'border-brand-500/30 bg-brand-500/15 font-medium text-brand-900'
                      : 'border-brand-800/10 text-brand-900/65 hover:border-brand-500/20 hover:bg-brand-500/5'
                  )}
                >
                  {rating === undefined ? 'Any' : `${rating}+`}
                </button>
              ))}
            </div>
          </div>
        </div>
      </FilterSection>
    </div>
  );
}

/**
 * The active filters as removable chips.
 *
 * Slugs are rendered through the taxonomy lists so a chip reads "Criminal Law",
 * not "criminal-law" — and falls back to the slug if the term has since been
 * retired, rather than rendering an empty chip.
 */
export function ActiveFilterChips({
  filters,
  onToggle,
  onUpdate,
}: Readonly<{
  filters: MarketplaceFilters;
  onToggle: (key: ArrayFilterKey, slug: string) => void;
  onUpdate: (patch: Partial<MarketplaceFilters>) => void;
}>) {
  const practiceAreasQuery = usePracticeAreasQuery();
  const countiesQuery = useCountiesQuery();
  const languagesQuery = useLanguagesQuery();
  const specializationsQuery = useSpecializationsQuery(
    filters.practice_area[0]
  );

  const labelFor = (key: ArrayFilterKey, slug: string) => {
    const lists: Record<ArrayFilterKey, TaxonomyTerm[]> = {
      practice_area: practiceAreasQuery.data ?? [],
      specialization: specializationsQuery.data ?? [],
      county: countiesQuery.data ?? [],
      language: languagesQuery.data ?? [],
    };
    return lists[key].find((term) => term.slug === slug)?.name ?? slug;
  };

  const chips: { key: string; label: string; onRemove: () => void }[] = [];

  for (const key of [
    'practice_area',
    'specialization',
    'county',
    'language',
  ] as const) {
    for (const slug of filters[key]) {
      chips.push({
        key: `${key}-${slug}`,
        label: labelFor(key, slug),
        onRemove: () => onToggle(key, slug),
      });
    }
  }

  if (filters.city) {
    chips.push({
      key: 'city',
      label: filters.city,
      onRemove: () => onUpdate({ city: '' }),
    });
  }
  if (filters.remote !== undefined) {
    chips.push({
      key: 'remote',
      label: filters.remote ? 'Remote available' : 'In person only',
      onRemove: () => onUpdate({ remote: undefined }),
    });
  }
  if (filters.verified !== undefined) {
    chips.push({
      key: 'verified',
      label: filters.verified ? 'Verified' : 'Not verified',
      onRemove: () => onUpdate({ verified: undefined }),
    });
  }
  if (filters.min_rating !== undefined) {
    chips.push({
      key: 'min_rating',
      label: `${filters.min_rating}+ stars`,
      onRemove: () => onUpdate({ min_rating: undefined }),
    });
  }

  if (chips.length === 0) return null;

  return (
    <div className="flex flex-wrap gap-2">
      {chips.map((chip) => (
        <button
          key={chip.key}
          type="button"
          onClick={chip.onRemove}
          className="group flex items-center gap-1.5 rounded-full border border-brand-700/15 bg-brand-500/10 px-3 py-1 text-xs text-brand-900/80 transition-all duration-200 hover:border-brand-700/30 hover:bg-brand-500/15"
        >
          <Check className="h-3 w-3 text-brand-700/50" aria-hidden />
          {chip.label}
          <X
            className="h-3 w-3 text-brand-900/65 transition-colors group-hover:text-brand-900/70"
            aria-hidden
          />
          <span className="sr-only">Remove filter</span>
        </button>
      ))}
    </div>
  );
}
