/**
 * Published reviews on a public profile (spec §60).
 *
 * `author` is not an identity — the backend returns a first name and last
 * initial, or "Verified client". There is no link back to the reviewer or to
 * the matter they brought, and there must not be one: tying a named person to a
 * specific legal problem is the disclosure spec §94 exists to prevent.
 */

import { useState } from 'react';
import { Flag, MessageSquareQuote } from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import type { Review } from '~/lib/types/marketplace';

import { StarRow } from './rating';
import { ReportReviewDialog } from './report-review-dialog';

const formatDate = (iso: string) =>
  new Date(iso).toLocaleDateString('en-KE', {
    year: 'numeric',
    month: 'long',
  });

export function ReviewCard({
  review,
  canReport = false,
}: Readonly<{ review: Review; canReport?: boolean }>) {
  const [isReporting, setIsReporting] = useState(false);

  return (
    <Card className="border border-brand-800/10">
      <CardContent className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-500/10 text-sm font-medium text-brand-800">
              {review.author.charAt(0).toUpperCase()}
            </span>
            <div>
              <p className="text-sm font-medium text-brand-950">
                {review.author}
                {review.is_mine && (
                  <span className="ml-2 text-xs font-normal text-brand-700/70">
                    Your review
                  </span>
                )}
                {/*
                  An invited review was solicited by the professional being
                  rated rather than earned through a platform engagement.
                  Labelling it is what keeps the rating honest.
                */}
                {review.is_invited && (
                  <span className="ml-2 text-xs font-normal text-brand-900/65">
                    Invited past client
                  </span>
                )}
              </p>
              <p className="text-xs text-brand-900/65">
                {formatDate(review.created_at)}
              </p>
            </div>
          </div>
          <StarRow rating={review.rating} />
        </div>

        {review.comment && (
          <p className="mt-3 text-sm leading-relaxed text-brand-900/80">
            {review.comment}
          </p>
        )}

        {/*
          Only the professional being reviewed sees this, and it flags rather
          than hides — the dialog is explicit about that.
        */}
        {canReport && !review.is_mine && (
          <div className="mt-3">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setIsReporting(true)}
              className="h-auto px-2 py-1 text-xs text-brand-900/65 hover:text-brand-900"
            >
              <Flag className="mr-1.5 h-3 w-3" />
              Report
            </Button>
          </div>
        )}
      </CardContent>

      {canReport && (
        <ReportReviewDialog
          reviewId={review.id}
          open={isReporting}
          onOpenChange={setIsReporting}
        />
      )}
    </Card>
  );
}

interface ReviewListProps {
  reviews: Review[];
  isLoading?: boolean;
  /** True only when the viewer is the professional these reviews are about. */
  canReport?: boolean;
  /** Total across all pages — drives the "showing N of M" affordance. */
  total?: number;
  onLoadMore?: () => void;
  hasMore?: boolean;
  isFetchingMore?: boolean;
}

export function ReviewList({
  reviews,
  isLoading,
  canReport,
  total,
  onLoadMore,
  hasMore,
  isFetchingMore,
}: Readonly<ReviewListProps>) {
  if (isLoading) {
    return (
      <div className="space-y-3">
        {[0, 1].map((key) => (
          <div
            key={key}
            className="h-28 animate-pulse rounded-xl border border-brand-800/10 bg-brand-500/5"
          />
        ))}
      </div>
    );
  }

  if (reviews.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-brand-800/15 px-6 py-10 text-center">
        <MessageSquareQuote
          className="mx-auto h-8 w-8 text-brand-700/25"
          aria-hidden
        />
        {/* Unrated, not badly rated — the wording matters for someone new. */}
        <p className="mt-3 text-sm font-medium text-brand-900/70">
          No reviews yet
        </p>
        <p className="mt-1 text-sm text-brand-900/65">
          Reviews appear here once a client has worked with them through Sheria
          Lab Africa.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {reviews.map((review) => (
        <ReviewCard key={review.id} review={review} canReport={canReport} />
      ))}

      {hasMore && onLoadMore && (
        <div className="pt-1 text-center">
          <Button
            variant="ghost"
            onClick={onLoadMore}
            disabled={isFetchingMore}
            className="border border-brand-800/10 text-brand-900/70 transition-all duration-300 hover:bg-brand-500/10 hover:text-brand-950"
          >
            {isFetchingMore
              ? 'Loading…'
              : `Show more reviews${total ? ` (${reviews.length} of ${total})` : ''}`}
          </Button>
        </div>
      )}
    </div>
  );
}
