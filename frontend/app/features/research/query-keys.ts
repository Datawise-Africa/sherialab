import type { LegalSearchParams } from '~/lib/types/research';

export const researchKeys = {
  all: ['legal-research'] as const,
  search: (params: LegalSearchParams) =>
    [...researchKeys.all, 'search', params] as const,
  source: (type: string, id: string) =>
    [...researchKeys.all, 'source', type, id] as const,
  projects: () => [...researchKeys.all, 'projects'] as const,
  project: (id: string) => [...researchKeys.projects(), id] as const,
};
