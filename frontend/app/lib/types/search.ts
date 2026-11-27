/**
 * Search shared types.
 *
 * Mirrors the backend's four real, independent filter dimensions:
 * `category`, `legal_domain`, `outcome`, `year`. The legacy `topics`
 * conflation has been removed — see datawise_gpt views.py CaseFiltersView.
 */

export type SearchSort = 'relevance' | 'newest' | 'oldest' | 'random';

export interface SearchCase {
  id: string | number;
  case_number?: string;
  case_name?: string;
  media_neutral_citation?: string;
  court_name?: string;
  court_level?: string;
  judges?: string;
  decision_date?: string;
  year?: number;
  filing_county?: string;
  parties?: string;
  summary?: string;
  summary_text?: string | null;
  introduction_and_background?: string | null;
  analysis_and_determination?: string | null;
  outcome?: string | null;
  category?: string;
  legal_domain?: string;
  source_url?: string;
  created_at?: string;
  updated_at?: string;
  // Display-friendly aliases sometimes returned for legacy callers
  title?: string;
  citation?: string;
  court?: string;
  judge?: string;
  keywords?: string[];
  content?: string;
  saved?: boolean;

  // ── Search highlighting ───────────────────────────────────────────────────
  // Present only on responses to a text query. Both carry `<mark>` around the
  // matched words and are rendered by parsing, never by injecting HTML.
  /** Excerpt from wherever the match was found — the evidence for the hit. */
  highlight?: string | null;
  /** The case title with the matched words marked. */
  name_highlight?: string | null;
  /** Which field matched: 'name', 'parties', 'judgment', … */
  matched_in?: string | null;
}

export interface FacetValue {
  value: string;
  count: number;
}

export interface YearFacet {
  value: number;
  count: number;
}

export interface SearchFacets {
  judges?: FacetValue[];
  courts?: FacetValue[];
  categories?: FacetValue[];
  legal_domains?: FacetValue[];
  outcomes?: FacetValue[];
  years?: YearFacet[];
}

export interface SearchPagination {
  page: number;
  page_size: number;
  total: number;
  total_pages?: number;
}

export interface SearchFiltersApplied {
  q?: string;
  courts?: string[];
  judges?: string[];
  categories?: string[];
  legal_domains?: string[];
  outcomes?: string[];
  years?: number[];
  year_from?: number | null;
  year_to?: number | null;
}

export interface SearchResponse {
  results: SearchCase[];
  /**
   * True when nothing matched the query as typed and these are trigram-similar
   * names instead. The UI must say so — silently showing "Mohammed" to someone
   * who searched "Mohamed" is what this whole change is correcting.
   */
  is_fuzzy?: boolean;
  pagination?: SearchPagination;
  facets?: SearchFacets;
  filters_applied?: SearchFiltersApplied;
}

export interface SearchFiltersResponse {
  judges?: FacetValue[];
  courts?: FacetValue[];
  categories?: FacetValue[];
  legal_domains?: FacetValue[];
  outcomes?: FacetValue[];
  years?: YearFacet[];
}

export interface SearchParams {
  q?: string;
  judges?: string[];
  courts?: string[];
  categories?: string[];
  legal_domains?: string[];
  outcomes?: string[];
  /** Discrete multi-select years; takes precedence over year_from/year_to. */
  years?: number[];
  year_from?: number;
  year_to?: number;
  page?: number;
  page_size?: number;
  sort?: SearchSort;
}
