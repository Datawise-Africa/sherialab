import { Loader2, X, Star, ExternalLink } from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Badge } from '~/components/ui/badge';
import type { SearchCase } from '~/lib/types/search';
import { formatLabel, formatFieldValue, isSafeUrl } from '~/lib/utils/text';
import { MarkedText, SEARCH_ONLY_FIELDS } from './highlighted-text';
import {
  getCaseTitle,
  getCaseCitation,
  getCaseCourt,
  getCaseJudge,
  getCaseTags,
  getCaseContent,
  type CaseTag,
} from '~/lib/utils/search-case';

const TAG_DIMENSION_LABEL: Record<CaseTag['dimension'], string> = {
  category: 'Category',
  legal_domain: 'Legal Domain',
  outcome: 'Outcome',
};

const TAG_DIMENSION_CLASSES: Record<CaseTag['dimension'], string> = {
  category: 'bg-brand-500/10 text-brand-900/80 border border-brand-700/15',
  legal_domain: 'bg-sky-500/10 text-sky-900/80 border border-sky-700/15',
  outcome: 'bg-amber-500/10 text-amber-900/85 border border-amber-700/20',
};

interface CaseDetailsDrawerProps {
  selectedCase: SearchCase;
  /** Words to mark in the full case text; empty when browsing without a query. */
  searchTerms: string[];
  isCaseLoading: boolean;
  onClose: () => void;
  onSave: (caseId: string | number) => void;
  onOpenInNewTab: (item: SearchCase) => void;
}

export function CaseDetailsDrawer({
  selectedCase,
  searchTerms,
  isCaseLoading,
  onClose,
  onSave,
  onOpenInNewTab,
}: Readonly<CaseDetailsDrawerProps>) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-end">
      <button
        type="button"
        className="absolute inset-0 bg-black/50 backdrop-blur-sm"
        onClick={onClose}
        aria-label="Close case details drawer"
      />
      <div className="relative w-[480px] h-full bg-white border-l border-black/10 overflow-y-auto shadow-2xl animate-in slide-in-from-right duration-300">
        <div className="p-6 space-y-6">
          {/* Drawer Header */}
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-light">
              Case <span className="font-bold">Details</span>
            </h2>
            <Button
              variant="ghost"
              size="sm"
              className="h-8 w-8 p-0 text-black/60 hover:text-black hover:bg-black/5 transition-all duration-300"
              onClick={onClose}
            >
              <X className="h-4 w-4" />
            </Button>
          </div>

          {/* Loading State */}
          {isCaseLoading && (
            <div className="flex items-center gap-2 rounded-xl border border-black/10 bg-black/5 px-4 py-3 text-sm text-black/60">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Loading case details...</span>
            </div>
          )}

          {/* Case Summary */}
          <div>
            <h3 className="text-lg font-light mb-3">
              {getCaseTitle(selectedCase)}
            </h3>
            <div className="space-y-2 text-sm bg-black/5 rounded-xl p-4 border border-black/5">
              <p className="flex items-start">
                <span className="text-black/60 w-20 flex-shrink-0">
                  Citation:
                </span>
                <span className="text-black/80 font-mono">
                  {getCaseCitation(selectedCase)}
                </span>
              </p>
              <p className="flex items-start">
                <span className="text-black/60 w-20 flex-shrink-0">Court:</span>
                <span className="text-black/80">
                  {getCaseCourt(selectedCase)}
                </span>
              </p>
              <p className="flex items-start">
                <span className="text-black/60 w-20 flex-shrink-0">Year:</span>
                <span className="text-black/80">
                  {selectedCase.year || '—'}
                </span>
              </p>
              <p className="flex items-start">
                <span className="text-black/60 w-20 flex-shrink-0">
                  Judges:
                </span>
                <span className="text-black/80">
                  {getCaseJudge(selectedCase)}
                </span>
              </p>
            </div>
          </div>

          {/* Tags — colour-coded per dimension (Category / Legal Domain / Outcome) */}
          <div className="space-y-2">
            <h4 className="text-xs font-medium text-black/60 uppercase tracking-wider">
              Tags
            </h4>
            <div className="flex flex-wrap gap-2">
              {getCaseTags(selectedCase).map((tag) => (
                <Badge
                  key={`drawer-tag-${tag.dimension}-${tag.label}`}
                  variant="secondary"
                  title={TAG_DIMENSION_LABEL[tag.dimension]}
                  className={TAG_DIMENSION_CLASSES[tag.dimension]}
                >
                  <span className="text-[10px] uppercase tracking-wider opacity-60 mr-1">
                    {TAG_DIMENSION_LABEL[tag.dimension]}
                  </span>
                  {tag.label}
                </Badge>
              ))}
            </div>
          </div>

          {/* Full Text */}
          <div className="space-y-2">
            <h4 className="text-xs font-medium text-black/60 uppercase tracking-wider">
              Full Text
            </h4>
            <div className="rounded-xl border border-black/10 p-4 text-sm whitespace-pre-wrap leading-relaxed bg-black/5 max-h-96 overflow-y-auto">
              {getCaseContent(selectedCase)}
            </div>
          </div>

          {/* All Fields */}
          <div className="space-y-2">
            <h4 className="text-xs font-medium text-black/60 uppercase tracking-wider">
              All Fields
            </h4>
            <div className="rounded-xl border border-black/10 p-4 space-y-3 bg-white">
              {Object.entries(selectedCase)
                .filter(
                  ([key, value]) =>
                    value !== undefined &&
                    value !== null &&
                    value !== '' &&
                    !SEARCH_ONLY_FIELDS.has(key)
                )
                .map(([key, value]) => (
                  <div key={`drawer-${key}`} className="text-sm">
                    <p className="text-xs font-medium text-black/60 mb-1">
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
                        className="text-black underline decoration-black/30 hover:decoration-black transition-all duration-200 break-all"
                      >
                        {value}
                      </a>
                    ) : (
                      <p className="text-black/80 whitespace-pre-wrap break-words leading-relaxed">
                        <MarkedText
                          text={formatFieldValue(value)}
                          terms={searchTerms}
                        />
                      </p>
                    )}
                  </div>
                ))}
            </div>
          </div>

          {/* Actions */}
          <div className="space-y-2 pt-2">
            <Button
              className="w-full bg-black hover:bg-black/90 text-white transition-all duration-300 hover:scale-[1.02] group"
              onClick={() => onSave(selectedCase.id)}
            >
              <Star
                className={`h-4 w-4 mr-2 transition-transform duration-300 group-hover:scale-110 ${
                  selectedCase.saved ? 'fill-white' : ''
                }`}
              />
              {selectedCase.saved ? 'Saved' : 'Save case'}
            </Button>
            <Button
              variant="ghost"
              className="w-full border border-black/10 text-black/60 hover:text-black hover:bg-black/5 transition-all duration-300"
              onClick={() => onOpenInNewTab(selectedCase)}
            >
              <ExternalLink className="h-4 w-4 mr-2" />
              View in new tab
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
