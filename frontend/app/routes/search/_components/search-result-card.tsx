import { Loader2, Star, Eye, Building, User, ExternalLink } from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Badge } from '~/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '~/components/ui/card';
import type { SearchCase } from '~/lib/types/search';
import {
  formatLabel,
  formatFieldValue,
  isSafeUrl,
  normalizeCaseId,
} from '~/lib/utils/text';
import {
  getCaseTitle,
  getCaseCitation,
  getCaseCourt,
  getCaseJudge,
  getCaseSummary,
  getCaseTags,
  type CaseTag,
} from '~/lib/utils/search-case';
import {
  HighlightedText,
  MarkedText,
  SEARCH_ONLY_FIELDS,
} from './highlighted-text';

/**
 * How the backend names the field a result matched on, in words a reader
 * recognises. Anything unmapped falls through to the raw value rather than
 * being hidden, so a new backend label shows up rather than disappearing.
 */
const MATCH_LABELS: Record<string, string> = {
  name: 'the case title',
  parties: 'the parties',
  citation: 'the citation',
  judges: 'the bench',
  summary: 'the summary',
  outcome: 'the outcome',
  background: 'the background',
  judgment: 'the judgment',
};

/**
 * Colour-code chips by their backend dimension so users can see at a glance
 * that Category, Legal Domain, and Outcome are independent properties of a
 * case rather than one undifferentiated "topics" pile.
 */
const TAG_DIMENSION_STYLE: Record<
  CaseTag['dimension'],
  { className: string; label: string }
> = {
  category: {
    className: 'bg-brand-500/10 text-brand-900/80 border border-brand-700/15',
    label: 'Category',
  },
  legal_domain: {
    className: 'bg-sky-500/10 text-sky-900/80 border border-sky-700/15',
    label: 'Legal Domain',
  },
  outcome: {
    className: 'bg-amber-500/10 text-amber-900/85 border border-amber-700/20',
    label: 'Outcome',
  },
};

interface SearchResultCardProps {
  item: SearchCase;
  index: number;
  /**
   * Words the user typed, marked wherever they appear on the card. The server
   * only excerpts two fields; these cover the rest — the citation, the court,
   * the bench and the summary — so a searched name is visibly marked in every
   * place it actually shows up.
   */
  searchTerms: string[];
  expandedCase: SearchCase;
  isExpanded: boolean;
  isExpandedLoading: boolean;
  onSave: (caseId: string | number) => void;
  onOpen: (item: SearchCase) => void;
  onToggleExpand: (item: SearchCase) => void;
  onOpenInNewTab: (item: SearchCase) => void;
}

export function SearchResultCard({
  item,
  index,
  searchTerms,
  expandedCase,
  isExpanded,
  isExpandedLoading,
  onSave,
  onOpen,
  onToggleExpand,
  onOpenInNewTab,
}: Readonly<SearchResultCardProps>) {
  const caseId = normalizeCaseId(item.id);
  const title = getCaseTitle(item);
  const citation = getCaseCitation(item);
  const court = getCaseCourt(item);
  const summary = getCaseSummary(item);
  const tags = getCaseTags(item);

  return (
    <Card
      className="border border-brand-800/10 hover:border-brand-500/25 transition-all duration-300 hover:shadow-lg animate-in fade-in slide-in-from-bottom-2"
      style={{ animationDelay: `${index * 50}ms` }}
    >
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1">
            <CardTitle className="text-xl font-light mb-3">
              {/*
                Prefers the server's marking, which is stem-aware; falls back to
                literal marking when the title matched nothing the parser
                recognised.
              */}
              <HighlightedText
                value={item.name_highlight}
                fallback={<MarkedText text={title} terms={searchTerms} />}
              />
            </CardTitle>
            <div className="flex flex-wrap items-center gap-3 text-sm text-brand-900/65 mb-3">
              <span className="font-mono bg-brand-500/10 px-2 py-1 rounded">
                <MarkedText text={citation} terms={searchTerms} />
              </span>
              <span className="flex items-center">
                <Building className="h-3 w-3 mr-1 text-brand-700/40" />
                <MarkedText text={court} terms={searchTerms} />
              </span>
              {item.year && (
                <span className="flex items-center">
                  <span className="w-1 h-1 bg-brand-700/20 rounded-full mr-2" />
                  {item.year}
                </span>
              )}
              <span className="flex items-center">
                <User className="h-3 w-3 mr-1 text-brand-700/40" />
                <MarkedText text={getCaseJudge(item)} terms={searchTerms} />
              </span>
            </div>
            {/*
              The excerpt that proves the hit. Without it a case matched deep in
              the judgment shows a summary containing none of the searched
              words, and a correct result reads as a false positive — which is
              precisely why search "felt" broken.
            */}
            {item.highlight ? (
              <div className="space-y-1.5">
                <p className="text-sm leading-relaxed text-brand-900/75 line-clamp-3">
                  <HighlightedText value={item.highlight} />
                </p>
                {item.matched_in && (
                  <p className="text-xs text-brand-900/65">
                    Matched in{' '}
                    {MATCH_LABELS[item.matched_in] ?? item.matched_in}
                  </p>
                )}
              </div>
            ) : (
              <p className="text-sm leading-relaxed text-brand-900/75 line-clamp-2">
                <MarkedText text={summary} terms={searchTerms} />
              </p>
            )}
          </div>

          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              size="sm"
              className={`h-8 w-8 p-0 transition-all duration-300 ${
                item.saved
                  ? 'text-brand-700'
                  : 'text-brand-900/65 hover:text-brand-800 hover:bg-brand-500/10'
              }`}
              onClick={() => onSave(item.id)}
            >
              <Star
                className={`h-4 w-4 ${item.saved ? 'fill-brand-700' : ''}`}
              />
            </Button>
            <Button
              variant="ghost"
              size="sm"
              className="h-8 w-8 p-0 text-brand-900/65 hover:text-brand-800 hover:bg-brand-500/10 transition-all duration-300"
              onClick={() => onOpen(item)}
            >
              <Eye className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent className="pt-0">
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {tags.map((tag) => {
              const style = TAG_DIMENSION_STYLE[tag.dimension];
              return (
                <Badge
                  key={`${caseId}-${tag.dimension}-${tag.label}`}
                  variant="secondary"
                  title={style.label}
                  className={`${style.className} hover:opacity-90 transition-all duration-200`}
                >
                  <span className="text-[10px] uppercase tracking-wider opacity-60 mr-1">
                    {style.label}
                  </span>
                  {tag.label}
                </Badge>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => onOpenInNewTab(expandedCase)}
              className="border border-brand-800/10 text-brand-900/65 hover:text-brand-900 hover:bg-brand-500/10 transition-all duration-300"
            >
              <ExternalLink className="h-3 w-3 mr-1" />
              View in new tab
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => onToggleExpand(item)}
              className="text-brand-900/65 hover:text-brand-900 hover:bg-brand-500/10 transition-all duration-300"
            >
              {isExpanded ? 'View less' : 'View more'}
            </Button>
          </div>

          {isExpanded && (
            <div className="rounded-xl border border-brand-800/10 p-5 bg-brand-500/10 animate-in fade-in duration-300">
              {isExpandedLoading ? (
                <div className="flex items-center gap-2 text-sm text-brand-900/65">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Loading full case details...
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-4">
                  {Object.entries(expandedCase)
                    .filter(
                      ([key, value]) =>
                        value !== undefined &&
                        value !== null &&
                        value !== '' &&
                        !SEARCH_ONLY_FIELDS.has(key)
                    )
                    .map(([key, value]) => (
                      <div key={`${caseId}-${key}`} className="text-sm">
                        <p className="text-xs font-medium text-brand-900/65 uppercase tracking-wider mb-1">
                          {formatLabel(key)}
                        </p>
                        {key === 'source_url' &&
                        typeof value === 'string' &&
                        value &&
                        isSafeUrl(value) ? (
                          <a
                            href={value}
                            target="_blank"
                            rel="noreferrer"
                            className="text-brand-800 underline decoration-brand-700/30 hover:decoration-brand-700 transition-all duration-200 break-all"
                          >
                            {value}
                          </a>
                        ) : (
                          <p className="text-brand-950/85 whitespace-pre-wrap break-words leading-relaxed">
                            <MarkedText
                              text={formatFieldValue(value)}
                              terms={searchTerms}
                            />
                          </p>
                        )}
                      </div>
                    ))}
                </div>
              )}
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
