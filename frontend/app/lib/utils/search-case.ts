/**
 * SearchCase field accessor and formatting functions.
 *
 * These extract display values from the SearchCase type, handling the many
 * optional/overlapping fields the API returns.
 */

import type { SearchCase } from '~/lib/types/search';
import { normalizeCaseId, pickText } from './text';

export const getCaseTitle = (item: SearchCase): string =>
  pickText(
    item.case_name,
    item.title,
    item.parties,
    item.media_neutral_citation,
    item.case_number,
    item.citation
  ) || `Case ${normalizeCaseId(item.id)}`;

export const getCaseCitation = (item: SearchCase): string =>
  item.media_neutral_citation ||
  item.case_number ||
  item.citation ||
  'No citation';

export const getCaseCourt = (item: SearchCase): string =>
  item.court_name || item.court_level || item.court || 'Unknown court';

export const getCaseJudge = (item: SearchCase): string =>
  item.judges || item.judge || '—';

export const getCaseSummary = (item: SearchCase): string =>
  pickText(
    item.summary,
    item.summary_text,
    item.introduction_and_background,
    item.analysis_and_determination,
    item.outcome
  ) || 'Open the case to view the full judgment details.';

/**
 * Tags to render on a case card. Each tag is annotated with the dimension it
 * came from so the UI can colour-code Category vs Legal Domain vs Outcome
 * (these are independent backend dimensions — never merge them into one
 * undifferentiated "topics" pile).
 */
export interface CaseTag {
  label: string;
  dimension: 'category' | 'legal_domain' | 'outcome';
}

/** Outcome rows can be full judgment paragraphs in the corpus; only chip the categorical ones. */
const OUTCOME_LABEL_MAX_LEN = 50;

export const getCaseTags = (item: SearchCase): CaseTag[] => {
  const tags: CaseTag[] = [];
  const seen = new Set<string>();
  const push = (
    label: string | undefined | null,
    dim: CaseTag['dimension']
  ) => {
    if (!label) return;
    const trimmed = String(label).trim();
    if (!trimmed) return;
    const key = `${dim}:${trimmed.toLowerCase()}`;
    if (seen.has(key)) return;
    seen.add(key);
    tags.push({ label: trimmed, dimension: dim });
  };
  push(item.category, 'category');
  push(item.legal_domain, 'legal_domain');
  if (
    item.outcome &&
    String(item.outcome).trim().length <= OUTCOME_LABEL_MAX_LEN
  ) {
    push(item.outcome, 'outcome');
  }
  return tags;
};

export const getCaseContent = (item: SearchCase): string =>
  item.content ||
  item.summary ||
  item.summary_text ||
  item.introduction_and_background ||
  item.analysis_and_determination ||
  item.outcome ||
  '';

/** Find first facet whose value includes any of the given keywords (case-insensitive). */
export const findFacetMatch = (
  facets: Array<{ value: string; count: number }>,
  keywords: string[]
): { value: string; count: number } | undefined => {
  const normalized = keywords.map((k) => k.toLowerCase());
  return facets.find((facet) =>
    normalized.some((kw) => facet.value.toLowerCase().includes(kw))
  );
};
