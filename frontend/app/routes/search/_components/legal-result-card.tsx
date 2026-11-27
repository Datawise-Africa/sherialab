import {
  BookOpen,
  ExternalLink,
  FileText,
  Landmark,
  Plus,
  Scale,
} from 'lucide-react';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Checkbox } from '~/components/ui/checkbox';
import type { LegalSearchResult } from '~/lib/types/research';

const ICONS = { case: Scale, constitution: Landmark, legislation: FileText };
const LABELS = {
  case: 'Case law',
  constitution: 'Constitution',
  legislation: 'Legislation',
};

interface Props {
  result: LegalSearchResult;
  selected: boolean;
  saved: boolean;
  canSave: boolean;
  onSelect: (result: LegalSearchResult) => void;
  onOpen: (result: LegalSearchResult) => void;
  onSave: (result: LegalSearchResult) => void;
}

export function LegalResultCard({
  result,
  selected,
  saved,
  canSave,
  onSelect,
  onOpen,
  onSave,
}: Readonly<Props>) {
  const Icon = ICONS[result.source_type];
  const court = String(result.metadata.court ?? '');
  const instrument = String(result.metadata.instrument ?? '');

  return (
    <article
      className={`rounded-2xl border bg-white p-5 transition-all hover:shadow-md ${
        selected
          ? 'border-gold-500 ring-2 ring-gold-400/20'
          : 'border-brand-900/10'
      }`}
    >
      <div className="flex items-start gap-3">
        <Checkbox
          checked={selected}
          onCheckedChange={() => onSelect(result)}
          aria-label={`Select ${result.citation || result.title}`}
          className="mt-1"
        />
        <div className="min-w-0 flex-1">
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <Badge className="gap-1 border-brand-800/10 bg-brand-50 text-brand-900 hover:bg-brand-50">
              <Icon className="h-3 w-3" />
              {LABELS[result.source_type]}
            </Badge>
            {result.locator && (
              <Badge
                variant="outline"
                className="border-gold-500/30 text-brand-900"
              >
                {result.locator}
              </Badge>
            )}
            {result.source_type === 'legislation' && (
              <Badge
                variant="outline"
                className={
                  result.is_current
                    ? 'border-emerald-300 bg-emerald-50 text-emerald-800'
                    : 'border-amber-300 bg-amber-50 text-amber-800'
                }
              >
                {result.is_current ? 'Current version' : 'Historical version'}
              </Badge>
            )}
          </div>

          <button
            type="button"
            onClick={() => onOpen(result)}
            className="text-left text-lg font-semibold leading-snug text-brand-950 hover:text-brand-700"
          >
            {result.title}
          </button>
          <p className="mt-1 font-mono text-xs text-brand-900/70">
            {result.citation}
          </p>
          {(court || instrument || result.date) && (
            <p className="mt-2 text-xs text-brand-900/65">
              {[court || instrument, result.date].filter(Boolean).join(' · ')}
            </p>
          )}
          <p className="mt-3 line-clamp-3 text-sm leading-relaxed text-brand-900/75">
            {result.snippet || 'Open this authority to read the full text.'}
          </p>

          <div className="mt-4 flex flex-wrap items-center gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => onOpen(result)}
              className="border-brand-900/15"
            >
              <BookOpen className="mr-1 h-3.5 w-3.5" />
              Read source
            </Button>
            {result.source_url && (
              <a
                href={result.source_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex h-8 items-center rounded-md px-2.5 text-xs font-medium text-brand-700 hover:bg-brand-50"
              >
                <ExternalLink className="mr-1 h-3.5 w-3.5" />
                Official source
              </a>
            )}
            <Button
              type="button"
              size="sm"
              variant="ghost"
              disabled={!canSave || saved}
              onClick={() => onSave(result)}
              className="text-brand-700"
            >
              <Plus className="mr-1 h-3.5 w-3.5" />
              {saved ? 'Saved to project' : 'Save to project'}
            </Button>
          </div>
        </div>
      </div>
    </article>
  );
}
