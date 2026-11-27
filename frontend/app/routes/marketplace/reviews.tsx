/**
 * `/marketplace/reviews` — leave a review, and manage the ones you left.
 *
 * Two sections, because they answer different questions: "is there anything
 * waiting for me to do?" and "what have I already said?". The first is driven
 * by `GET /reviews/eligible/`, which applies exactly the rule submission does,
 * so the prompt never offers a review that POST would refuse.
 */

import { useState } from 'react';
import { Link } from 'react-router';
import { Loader2, Star } from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import {
  useDeleteReviewMutation,
  useEligibleEngagementsQuery,
  useMyReviewsQuery,
} from '~/features/marketplace';
import type {
  EligibleEngagement,
  MyReview,
  ReviewStatus,
} from '~/lib/types/marketplace';
import { generateSEOTags } from '~/lib/utils/seo';
import { cn } from '~/lib/utils';

import { ReviewDialog } from './_components/review-dialog';
import {
  formatRequestDate,
  RequestListSkeleton,
  RequestsEmpty,
  RequireAuth,
} from './_components/request-shell';
import { requireClient } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'My Reviews',
    description:
      'Review the advocates and law firms you have worked with on Sheria Lab.',
    url: '/marketplace/reviews',
  });
}

const profileHref = (professional: { type: string; id: string }) =>
  `/${professional.type === 'lawyer' ? 'lawyers' : 'firms'}/${professional.id}`;

function Stars({ rating }: Readonly<{ rating: number }>) {
  return (
    <span className="flex items-center gap-0.5" aria-label={`${rating} of 5`}>
      {[1, 2, 3, 4, 5].map((star) => (
        <Star
          key={star}
          className={cn(
            'h-3.5 w-3.5',
            star <= rating ? 'fill-gold-400 text-gold-400' : 'text-brand-900/20'
          )}
          aria-hidden
        />
      ))}
    </span>
  );
}

/**
 * A hidden or removed review is still shown to its author, with the reason it
 * is not on the profile — watching it silently vanish would be worse.
 */
const STATUS_NOTE: Partial<Record<ReviewStatus, string>> = {
  reported:
    'Reported by the professional and under review. It is still public.',
  hidden: 'Hidden by moderation. It is not visible on their profile.',
  removed: 'Removed by moderation. It is not visible on their profile.',
  pending: 'Awaiting moderation before it appears on their profile.',
};

function EligibleCard({
  engagement,
}: Readonly<{ engagement: EligibleEngagement }>) {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <Card className="border-gold-400/40 bg-gold-50/40">
      <CardContent className="flex flex-wrap items-center justify-between gap-3 p-5">
        <div className="min-w-0">
          <p className="text-sm font-medium text-brand-950">
            How did it go with{' '}
            <Link
              to={profileHref(engagement.professional)}
              className="underline-offset-2 hover:underline"
            >
              {engagement.professional.name}
            </Link>
            ?
          </p>
          <p className="mt-0.5 text-sm text-brand-900/65">
            {engagement.title} · {engagement.practice_area} · accepted{' '}
            {formatRequestDate(engagement.responded_at)}
          </p>
        </div>
        <Button size="sm" onClick={() => setIsOpen(true)}>
          Leave a review
        </Button>
      </CardContent>

      <ReviewDialog
        open={isOpen}
        onOpenChange={setIsOpen}
        professionalName={engagement.professional.name}
        legalRequestId={engagement.id}
      />
    </Card>
  );
}

function MyReviewCard({ review }: Readonly<{ review: MyReview }>) {
  const [isEditing, setIsEditing] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const deleteReview = useDeleteReviewMutation();

  const note = STATUS_NOTE[review.status];

  return (
    <Card className="border-brand-800/10">
      <CardContent className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <Link
              to={profileHref(review.professional)}
              className="text-base font-medium text-brand-950 underline-offset-2 hover:underline"
            >
              {review.professional.name}
            </Link>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <Stars rating={review.rating} />
              <span className="text-xs text-brand-900/65">
                {formatRequestDate(review.created_at)}
              </span>
              {review.status !== 'published' && (
                <Badge variant="outline" className="text-xs">
                  {review.status_display}
                </Badge>
              )}
            </div>
          </div>
        </div>

        <p className="mt-3 text-sm leading-relaxed whitespace-pre-wrap text-brand-900/80">
          {review.comment}
        </p>

        {note && (
          <p className="mt-3 rounded-lg bg-brand-900/5 px-3 py-2 text-xs text-brand-900/65">
            {note}
          </p>
        )}

        {deleteReview.isError && (
          <Alert variant="destructive" className="mt-3">
            <AlertDescription>{deleteReview.error.message}</AlertDescription>
          </Alert>
        )}

        <div className="mt-4 flex flex-wrap gap-2">
          {confirmingDelete ? (
            <>
              <Button
                size="sm"
                variant="destructive"
                disabled={deleteReview.isPending}
                onClick={() => deleteReview.mutate(review.id)}
              >
                {deleteReview.isPending && (
                  <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
                )}
                Yes, delete it
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => setConfirmingDelete(false)}
              >
                Keep it
              </Button>
            </>
          ) : (
            <>
              <Button
                size="sm"
                variant="outline"
                onClick={() => setIsEditing(true)}
              >
                Edit
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => setConfirmingDelete(true)}
              >
                Delete
              </Button>
            </>
          )}
        </div>
      </CardContent>

      <ReviewDialog
        open={isEditing}
        onOpenChange={setIsEditing}
        professionalName={review.professional.name}
        reviewId={review.id}
        initialRating={review.rating}
        initialComment={review.comment}
      />
    </Card>
  );
}

function ReviewsView() {
  const eligible = useEligibleEngagementsQuery();
  const myReviews = useMyReviewsQuery();

  const engagements = eligible.data ?? [];
  const reviews = myReviews.data?.results ?? [];

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="pb-6">
        <h1 className="text-2xl font-light tracking-tight text-brand-950">
          Reviews
        </h1>
        <p className="mt-1 text-sm text-brand-900/65">
          Your experience helps the next person choose. Reviews publish
          immediately and you can edit or remove yours at any time.
        </p>
      </header>

      {engagements.length > 0 && (
        <section className="pb-8">
          <h2 className="pb-3 text-sm font-medium tracking-wide text-brand-900/65 uppercase">
            Waiting for your review
          </h2>
          <div className="space-y-3">
            {engagements.map((engagement) => (
              <EligibleCard key={engagement.id} engagement={engagement} />
            ))}
          </div>
        </section>
      )}

      <section>
        <h2 className="pb-3 text-sm font-medium tracking-wide text-brand-900/65 uppercase">
          Reviews you have left
        </h2>

        {myReviews.isLoading ? (
          <RequestListSkeleton />
        ) : reviews.length === 0 ? (
          <RequestsEmpty
            title="No reviews yet"
            description="Once an advocate or firm accepts your request, you can review how it went."
          />
        ) : (
          <div className="space-y-3">
            {reviews.map((review) => (
              <MyReviewCard key={review.id} review={review} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

export default function MyReviewsPage() {
  return (
    <div className="min-h-screen bg-brand-50/40">
      <RequireAuth
        title="Sign in to manage your reviews"
        description="Your reviews are tied to your account and the engagements you have had."
      >
        <ReviewsView />
      </RequireAuth>
    </div>
  );
}

/**
 * Refused on the server, before this route renders a byte.
 *
 * `.server` so it never reaches the browser bundle. The in-page guard stays as
 * the answer for a client-side navigation; this is what stops a typed URL from
 * rendering the surface at all, rather than showing it and bouncing.
 */
/**
 * Client-only: writing and managing reviews.
 *
 * A professional account has no outgoing requests and writes no reviews, so
 * this surface is not theirs — they are sent to their own dashboard rather
 * than shown an empty version of somebody else's page.
 */
export const middleware = [requireClient];
