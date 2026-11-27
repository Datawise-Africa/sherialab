/**
 * Composition hook — bundles all dashboard queries and derives stats.
 *
 * Stats are computed from the real backend dimensions:
 *   - criminal/civil counts come from dedicated `legal_domains` queries
 *   - appeals/orders are detected from the `categories` facet
 *   - "trending" is derived from the legal_domains facet (not a fake topics pile)
 */

import {
  useDashboardAllCasesQuery,
  useDashboardCriminalQuery,
  useDashboardCivilQuery,
  useDashboardCurrentYearQuery,
  useDashboardRecentQuery,
  useDashboardFeaturedQuery,
} from './queries';
import { findFacetMatch } from '~/lib/utils/search-case';
import type { SearchFiltersResponse } from '~/lib/types/search';

export interface DashboardStats {
  totalCases: number;
  criminalCases: number;
  civilCases: number;
  appealsCases: number;
  ordersCases: number;
  recentJudgments: number;
  activeJudges: number;
  /** Top legal-domain breakdown for the sidebar "Trending" panel. */
  trendingLegalDomains: Array<{ name: string; count: number }>;
}

export function useDashboardData(availableFilters: SearchFiltersResponse) {
  const allCasesQuery = useDashboardAllCasesQuery();
  const criminalQuery = useDashboardCriminalQuery();
  const civilQuery = useDashboardCivilQuery();
  const currentYearQuery = useDashboardCurrentYearQuery();
  const recentQuery = useDashboardRecentQuery();
  const featuredQuery = useDashboardFeaturedQuery();

  const stats: DashboardStats | null = allCasesQuery.data
    ? {
        totalCases: allCasesQuery.data.pagination?.total ?? 0,
        criminalCases: criminalQuery.data?.pagination?.total ?? 0,
        civilCases: civilQuery.data?.pagination?.total ?? 0,
        // Appeals + Orders are case categories (e.g. "Order", "Appeal"), so
        // search them in the `categories` facet rather than legal_domains.
        appealsCases:
          findFacetMatch(allCasesQuery.data.facets?.categories ?? [], [
            'appeal',
            'appellate',
          ])?.count ?? 0,
        ordersCases:
          findFacetMatch(allCasesQuery.data.facets?.categories ?? [], [
            'order',
            'orders',
          ])?.count ?? 0,
        recentJudgments: currentYearQuery.data?.pagination?.total ?? 0,
        activeJudges: availableFilters.judges?.length ?? 0,
        trendingLegalDomains: (allCasesQuery.data.facets?.legal_domains ?? [])
          .filter((t) => t.count > 0)
          .slice(0, 5)
          .map((t) => ({ name: t.value, count: t.count })),
      }
    : null;

  return {
    stats,
    recentCases: recentQuery.data?.results ?? [],
    featuredCases: featuredQuery.data?.results ?? [],
  };
}
