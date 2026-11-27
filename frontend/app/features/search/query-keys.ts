/**
 * Search query keys.
 */

export const searchKeys = {
  all: ['search'] as const,
  cases: () => [...searchKeys.all, 'cases'] as const,
  caseDetail: (id: string) => [...searchKeys.all, 'case', id] as const,
  saved: () => [...searchKeys.all, 'saved'] as const,
  dashboard: () => [...searchKeys.all, 'dashboard'] as const,
} as const;
