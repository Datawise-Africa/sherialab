import { RotateCcw, SlidersHorizontal } from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Checkbox } from '~/components/ui/checkbox';
import type {
  LegalSearchParams,
  LegalSearchResponse,
} from '~/lib/types/research';

interface Props {
  params: LegalSearchParams;
  facets?: LegalSearchResponse['facets'];
  onChange: (patch: Partial<LegalSearchParams>) => void;
  onReset: () => void;
}

function SelectFilter({
  label,
  value,
  options,
  onChange,
}: Readonly<{
  label: string;
  value?: string;
  options?: Array<{ value: string | number; label?: string; count: number }>;
  onChange: (value: string) => void;
}>) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-xs font-semibold text-brand-900/70">
        {label}
      </span>
      <select
        value={value ?? ''}
        onChange={(event) => onChange(event.target.value)}
        className="h-10 w-full rounded-lg border border-brand-900/15 bg-white px-3 text-sm text-brand-950 outline-none focus:border-gold-500 focus:ring-2 focus:ring-gold-400/20"
      >
        <option value="">Any</option>
        {(options ?? []).map((option) => (
          <option key={String(option.value)} value={String(option.value)}>
            {option.label ?? option.value} ({option.count.toLocaleString()})
          </option>
        ))}
      </select>
    </label>
  );
}

export function ResearchFilters({
  params,
  facets,
  onChange,
  onReset,
}: Readonly<Props>) {
  const sources = params.source_types ?? [
    'case',
    'constitution',
    'legislation',
  ];
  const showCases = sources.includes('case');
  const showConstitution = sources.includes('constitution');
  const showLegislation = sources.includes('legislation');

  return (
    <aside className="space-y-5 rounded-2xl border border-brand-900/10 bg-white p-4 lg:sticky lg:top-24">
      <div className="flex items-center justify-between">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-brand-950">
          <SlidersHorizontal className="h-4 w-4 text-gold-600" /> Refine
          research
        </h2>
        <Button type="button" size="sm" variant="ghost" onClick={onReset}>
          <RotateCcw className="mr-1 h-3.5 w-3.5" /> Reset
        </Button>
      </div>

      {showCases && (
        <section className="space-y-3 border-t border-brand-900/10 pt-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-brand-900/55">
            Case law
          </p>
          <SelectFilter
            label="Court level"
            value={params.courts?.[0]}
            options={facets?.courts}
            onChange={(value) =>
              onChange({ courts: value ? [value] : undefined })
            }
          />
          <SelectFilter
            label="Legal domain"
            value={params.legal_domains?.[0]}
            options={facets?.legal_domains}
            onChange={(value) =>
              onChange({ legal_domains: value ? [value] : undefined })
            }
          />
          <SelectFilter
            label="Decision type"
            value={params.categories?.[0]}
            options={facets?.categories}
            onChange={(value) =>
              onChange({ categories: value ? [value] : undefined })
            }
          />
          <div className="grid grid-cols-2 gap-2">
            <label className="text-xs font-semibold text-brand-900/70">
              From year
              <input
                type="number"
                value={params.year_from ?? ''}
                onChange={(event) =>
                  onChange({
                    year_from: event.target.value
                      ? Number(event.target.value)
                      : undefined,
                  })
                }
                className="mt-1.5 h-10 w-full rounded-lg border border-brand-900/15 px-2 text-sm"
              />
            </label>
            <label className="text-xs font-semibold text-brand-900/70">
              To year
              <input
                type="number"
                value={params.year_to ?? ''}
                onChange={(event) =>
                  onChange({
                    year_to: event.target.value
                      ? Number(event.target.value)
                      : undefined,
                  })
                }
                className="mt-1.5 h-10 w-full rounded-lg border border-brand-900/15 px-2 text-sm"
              />
            </label>
          </div>
        </section>
      )}

      {showConstitution && (
        <section className="space-y-3 border-t border-brand-900/10 pt-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-brand-900/55">
            Constitution
          </p>
          <SelectFilter
            label="Chapter"
            value={params.chapters?.[0]}
            options={facets?.chapters}
            onChange={(value) =>
              onChange({ chapters: value ? [value] : undefined })
            }
          />
        </section>
      )}

      {showLegislation && (
        <section className="space-y-3 border-t border-brand-900/10 pt-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-brand-900/55">
            Legislation
          </p>
          <SelectFilter
            label="Instrument"
            value={params.instruments?.[0]}
            options={facets?.instruments}
            onChange={(value) =>
              onChange({ instruments: value ? [value] : undefined })
            }
          />
          <SelectFilter
            label="Instrument type"
            value={params.instrument_types?.[0]}
            options={facets?.instrument_types}
            onChange={(value) =>
              onChange({ instrument_types: value ? [value] : undefined })
            }
          />
          <SelectFilter
            label="Provision type"
            value={params.provision_types?.[0]}
            options={facets?.provision_types}
            onChange={(value) =>
              onChange({ provision_types: value ? [value] : undefined })
            }
          />
          <div className="flex items-center gap-2 text-sm text-brand-900/75">
            <Checkbox
              id="current-legislation-only"
              checked={params.current_only !== false}
              onCheckedChange={(checked) =>
                onChange({ current_only: checked === true })
              }
            />
            <label htmlFor="current-legislation-only">
              Current legislation only
            </label>
          </div>
        </section>
      )}
    </aside>
  );
}
