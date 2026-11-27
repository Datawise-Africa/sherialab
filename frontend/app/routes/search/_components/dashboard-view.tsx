import {
  Award,
  BarChart3,
  Clock,
  Loader2,
  Scale,
  TrendingUp,
  Users,
} from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Badge } from '~/components/ui/badge';
import { Card, CardContent } from '~/components/ui/card';
import type { SearchCase } from '~/lib/types/search';
import {
  formatLabel,
  formatFieldValue,
  normalizeCaseId,
} from '~/lib/utils/text';
import {
  getCaseTitle,
  getCaseCitation,
  getCaseCourt,
  getCaseSummary,
} from '~/lib/utils/search-case';
import type { DashboardStats } from './types';

interface DashboardViewProps {
  dashboardStats: DashboardStats | null;
  recentCases: SearchCase[];
  featuredCases: SearchCase[];
  expandedResultIds: Record<string, boolean>;
  expandedLoadingIds: Record<string, boolean>;
  caseDetailsById: Record<string, SearchCase>;
  onViewMoreToggle: (item: SearchCase) => void;
  onOpenCase: (item: SearchCase) => void;
}

export function DashboardView({
  dashboardStats,
  recentCases,
  featuredCases,
  expandedResultIds,
  expandedLoadingIds,
  caseDetailsById,
  onViewMoreToggle,
  onOpenCase,
}: Readonly<DashboardViewProps>) {
  return (
    <div className="space-y-8">
      <div className="space-y-6">
        {/* Stats Grid */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[
            {
              icon: Scale,
              trailIcon: TrendingUp,
              value: dashboardStats?.totalCases,
              label: 'Total Cases',
            },
            // Criminal / Civil / Orders are not here any more: the rail's
            // Quick Picks already show those counts *and* filter by them, so
            // repeating them as inert cards said the same number twice on one
            // screen (S2). What is left describes the corpus, which nothing
            // else does.
            {
              icon: Clock,
              trailIcon: BarChart3,
              value: dashboardStats?.recentJudgments,
              label: 'This Year',
            },
            {
              icon: Users,
              trailIcon: TrendingUp,
              value: dashboardStats?.activeJudges,
              label: 'Active Judges',
            },
          ].map((stat) => (
            <div
              key={stat.label}
              className="bg-black/5 rounded-2xl p-5 border border-black/5 hover:border-black/20 transition-all duration-300 group"
            >
              <div className="flex items-center justify-between mb-3">
                <stat.icon className="h-5 w-5 text-black/60 group-hover:text-black/60 transition-colors duration-300" />
                <stat.trailIcon className="h-4 w-4 text-black/20" />
              </div>
              <p className="text-3xl font-light text-black mb-1">
                {stat.value !== undefined && stat.value !== null
                  ? stat.value.toLocaleString()
                  : '—'}
              </p>
              <p className="text-xs text-black/60">{stat.label}</p>
            </div>
          ))}
        </div>

        {/* The "Cases" marquee stood here. It scrolled the same judgments
            listed directly below it, clipped titles mid-word at the container
            edge, and moved — so a title was hard to read and a moving target
            to click. Deleting it loses nothing the page does not already say
            (S1). */}

        {/* Recent Cases */}
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-medium text-black/60">
              Recent Judgments
            </h3>
          </div>
          <div className="space-y-4">
            {recentCases.map((case_) => {
              const caseId = normalizeCaseId(case_.id);
              const expandedCase = caseDetailsById[caseId] || case_;
              const isExpanded = Boolean(expandedResultIds[caseId]);
              const isExpandedLoading = Boolean(expandedLoadingIds[caseId]);

              return (
                <Card
                  key={caseId}
                  className="border border-black/10 hover:border-black/20 transition-all duration-300"
                >
                  <CardContent className="p-4">
                    <div>
                      <p className="text-sm font-medium text-black mb-2 line-clamp-1">
                        {getCaseTitle(case_)}
                      </p>
                      <p className="text-xs text-black/60 mb-2">
                        {getCaseCitation(case_)}
                      </p>
                      <div className="flex items-center gap-2 mb-3">
                        <Badge
                          variant="secondary"
                          className="bg-black/5 text-black/60 border-0 text-xs"
                        >
                          {getCaseCourt(case_)}
                        </Badge>
                        {case_.year && (
                          <span className="text-xs text-black/60">
                            {case_.year}
                          </span>
                        )}
                      </div>

                      {/* Expandable Content */}
                      <div className="space-y-3">
                        <p className="text-sm leading-relaxed text-black/70 line-clamp-2">
                          {getCaseSummary(case_)}
                        </p>

                        {isExpanded && (
                          <div className="rounded-lg border border-black/10 p-4 bg-black/5 animate-in fade-in duration-300 space-y-3">
                            {isExpandedLoading ? (
                              <div className="flex items-center gap-2 text-sm text-black/60">
                                <Loader2 className="h-4 w-4 animate-spin" />
                                Loading full case details...
                              </div>
                            ) : (
                              <div className="grid grid-cols-1 gap-3">
                                {Object.entries(expandedCase)
                                  .filter(
                                    ([, value]) =>
                                      value !== undefined &&
                                      value !== null &&
                                      value !== ''
                                  )
                                  .slice(0, 10)
                                  .map(([key, value]) => (
                                    <div
                                      key={`${caseId}-${key}`}
                                      className="text-sm"
                                    >
                                      <p className="text-xs font-medium text-black/60 uppercase tracking-wider mb-1">
                                        {formatLabel(key)}
                                      </p>
                                      <p className="text-black/80 line-clamp-2">
                                        {formatFieldValue(value)}
                                      </p>
                                    </div>
                                  ))}
                              </div>
                            )}
                          </div>
                        )}

                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => onViewMoreToggle(case_)}
                          className="text-black/60 hover:text-black hover:bg-black/5 transition-all duration-300 h-auto p-0"
                        >
                          {isExpanded ? 'View less' : 'View more'}
                        </Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>

        {/* Featured Cases */}
        <div className="space-y-4">
          <h3 className="text-sm font-medium text-black/60">Featured Cases</h3>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
            {featuredCases.map((case_) => (
              <Card
                key={normalizeCaseId(case_.id)}
                className="border border-black/5 hover:border-black/20 hover:shadow-lg transition-all duration-300 cursor-pointer"
                onClick={() => onOpenCase(case_)}
              >
                <CardContent className="p-4">
                  <Award className="h-4 w-4 text-black/60 mb-2" />
                  <p className="text-sm font-medium text-black mb-1 line-clamp-2">
                    {getCaseTitle(case_)}
                  </p>
                  <p className="text-xs text-black/60 mb-2">
                    {getCaseCitation(case_)}
                  </p>
                  <div className="flex items-center justify-between">
                    <Badge
                      variant="secondary"
                      className="bg-black/5 text-black/60 border-0 text-xs"
                    >
                      {getCaseCourt(case_)}
                    </Badge>
                    <span className="text-xs text-black/60">{case_.year}</span>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
