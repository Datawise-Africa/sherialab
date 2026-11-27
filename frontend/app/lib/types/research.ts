export type LegalSourceType = 'case' | 'constitution' | 'legislation';
export type ResearchSort = 'relevance' | 'newest' | 'oldest';

export interface LegalSearchResult {
  source_type: LegalSourceType;
  id: string;
  title: string;
  citation: string;
  locator: string;
  date: string | null;
  status: string;
  is_current: boolean;
  source_url: string;
  snippet: string;
  matched_in: string;
  score: number;
  metadata: Record<string, string | number | boolean | null>;
  content?: string;
}

export interface ResearchFacet {
  value: string;
  label?: string;
  count: number;
  is_current?: boolean;
}

export interface LegalSearchParams {
  q?: string;
  source_types?: LegalSourceType[];
  page?: number;
  page_size?: number;
  sort?: ResearchSort;
  courts?: string[];
  judges?: string[];
  categories?: string[];
  legal_domains?: string[];
  outcomes?: string[];
  years?: number[];
  year_from?: number;
  year_to?: number;
  chapters?: string[];
  instruments?: string[];
  instrument_types?: string[];
  statuses?: string[];
  provision_types?: string[];
  current_only?: boolean;
}

export interface LegalSearchResponse {
  results: LegalSearchResult[];
  pagination: {
    page: number;
    page_size: number;
    total: number;
    total_pages: number;
  };
  source_counts: Record<LegalSourceType, number>;
  facets: {
    source_types: ResearchFacet[];
    chapters: ResearchFacet[];
    instruments: ResearchFacet[];
    instrument_types: ResearchFacet[];
    statuses: ResearchFacet[];
    provision_types: ResearchFacet[];
    courts: ResearchFacet[];
    judges: ResearchFacet[];
    categories: ResearchFacet[];
    legal_domains: ResearchFacet[];
    outcomes: ResearchFacet[];
    years: Array<{ value: number; count: number }>;
  };
  query_interpretation: {
    kind: string;
    locator: string | null;
    preferred_source: LegalSourceType | null;
  };
  is_fuzzy: boolean;
  fuzzy_sources: LegalSourceType[];
  filters_applied: Record<string, unknown>;
  latency_ms: number;
}

export interface ResearchIssue {
  id: string;
  title: string;
  question: string;
  position: number;
}

export interface ResearchItem {
  id: string;
  project: string;
  issue: string | null;
  source_type: LegalSourceType;
  source_id: string;
  title: string;
  citation: string;
  locator: string;
  source_url: string;
  stance: 'neutral' | 'supporting' | 'adverse';
  note: string;
  metadata: Record<string, unknown>;
  saved_at: string;
  updated_at: string;
}

export interface ResearchNote {
  id: string;
  project: string;
  issue: string | null;
  item: string | null;
  body: string;
  created_at: string;
  updated_at: string;
}

export interface SavedResearchSearch {
  id: string;
  project: string | null;
  name: string;
  query: string;
  source_types: LegalSourceType[];
  filters: Record<string, unknown>;
  created_at: string;
}

export interface ResearchProject {
  id: string;
  title: string;
  description: string;
  research_question: string;
  status: 'active' | 'archived';
  item_count?: number;
  issues: ResearchIssue[];
  items: ResearchItem[];
  notes: ResearchNote[];
  saved_searches: SavedResearchSearch[];
  created_at: string;
  updated_at: string;
}

export interface ResearchAssistantResponse {
  response: string;
  sources: Array<Record<string, unknown>>;
  task_type?: string;
  selected_source_count: number;
}
