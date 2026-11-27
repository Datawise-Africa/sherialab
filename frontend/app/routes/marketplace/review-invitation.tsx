/**
 * `/review-invitation/:token` — the past client's review form (spec §63).
 *
 * Fully anonymous and deliberately outside the app shell: the person opening
 * this has no account, has probably never seen Sheria Lab, and arrived from
 * a link their advocate sent them. A nav bar inviting them to "sign in" or
 * "find a lawyer" would be noise around the one thing they came to do.
 *
 * Every invalid token — wrong, spent, revoked, expired — renders the same
 * message. The backend makes them indistinguishable on purpose, and guessing
 * on the client's behalf would undo that.
 */

import { useState } from 'react';
import { useParams } from 'react-router';
import { CheckCircle2, Loader2, Scale, Star } from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Label } from '~/components/ui/label';
import { Textarea } from '~/components/ui/textarea';
import {
  usePublicInvitationQuery,
  useSubmitInvitedReviewMutation,
} from '~/features/marketplace';
import { reviewSchema } from '~/lib/schema/marketplace.schema';
import { generateSEOTags } from '~/lib/utils/seo';
import { cn } from '~/lib/utils';

export function meta() {
  return generateSEOTags({
    title: 'Leave a Review',
    description:
      'Share your experience with a legal professional you worked with.',
    // A tokenised, single-use page has nothing to offer an index, and the URL
    // itself is a credential.
    noIndex: true,
  });
}

const RATING_LABELS: Record<number, string> = {
  1: 'Poor',
  2: 'Below expectations',
  3: 'Satisfactory',
  4: 'Good',
  5: 'Excellent',
};

function Shell({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-brand-50/40 px-4 py-12">
      <div className="w-full max-w-lg">
        <div className="flex items-center justify-center gap-2 pb-6">
          <Scale className="h-5 w-5 text-brand-800" aria-hidden />
          <span className="text-sm font-medium tracking-wide text-brand-900/70">
            Sheria Lab
          </span>
        </div>
        {children}
      </div>
    </div>
  );
}

function StarInput({
  value,
  onChange,
}: Readonly<{ value: number; onChange: (rating: number) => void }>) {
  const [hovered, setHovered] = useState(0);
  const shown = hovered || value;

  return (
    <div>
      <div
        className="flex items-center gap-1"
        role="radiogroup"
        aria-label="Rating"
        onMouseLeave={() => setHovered(0)}
      >
        {[1, 2, 3, 4, 5].map((star) => (
          <button
            key={star}
            type="button"
            role="radio"
            aria-checked={value === star}
            aria-label={`${star} ${star === 1 ? 'star' : 'stars'}`}
            onClick={() => onChange(star)}
            onMouseEnter={() => setHovered(star)}
            className="rounded p-0.5 transition-transform duration-150 hover:scale-110 focus-visible:ring-2 focus-visible:ring-gold-400/60 focus-visible:outline-none"
          >
            <Star
              className={cn(
                'h-8 w-8 transition-colors duration-150',
                star <= shown
                  ? 'fill-gold-400 text-gold-400'
                  : 'text-brand-900/25'
              )}
            />
          </button>
        ))}
      </div>
      <p className="mt-1 h-4 text-xs text-brand-900/65">
        {shown ? RATING_LABELS[shown] : 'Tap a star to rate'}
      </p>
    </div>
  );
}

export default function ReviewInvitationPage() {
  const { token } = useParams();
  const invitation = usePublicInvitationQuery(token);
  const submitReview = useSubmitInvitedReviewMutation(token);

  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState('');
  const [validationError, setValidationError] = useState<string | null>(null);

  if (invitation.isLoading) {
    return (
      <Shell>
        <Card className="border-brand-800/10">
          <CardContent className="p-10 text-center">
            <Loader2 className="mx-auto h-5 w-5 animate-spin text-brand-900/65" />
          </CardContent>
        </Card>
      </Shell>
    );
  }

  if (invitation.isError || !invitation.data) {
    return (
      <Shell>
        <Card className="border-brand-800/10">
          <CardContent className="p-8 text-center">
            <h1 className="text-lg font-medium text-brand-950">
              This link isn&apos;t valid
            </h1>
            <p className="mx-auto mt-2 max-w-sm text-sm text-brand-900/65">
              It may already have been used, it may have been withdrawn, or it
              may have expired. If you still want to leave a review, ask the
              advocate or firm to send you a new link.
            </p>
          </CardContent>
        </Card>
      </Shell>
    );
  }

  if (submitReview.isSuccess) {
    return (
      <Shell>
        <Card className="border-brand-800/10">
          <CardContent className="p-8 text-center">
            <CheckCircle2
              className="mx-auto h-10 w-10 text-emerald-600"
              aria-hidden
            />
            <h1 className="mt-4 text-lg font-medium text-brand-950">
              Thank you
            </h1>
            <p className="mx-auto mt-2 max-w-sm text-sm text-brand-900/65">
              Your review has been submitted. Our team checks invited reviews
              before they appear, so it won&apos;t show on the profile straight
              away.
            </p>
          </CardContent>
        </Card>
      </Shell>
    );
  }

  const { professional, client_name: clientName } = invitation.data;

  const submit = () => {
    const parsed = reviewSchema.safeParse({ rating, comment });
    if (!parsed.success) {
      setValidationError(parsed.error.issues[0]?.message ?? 'Check the form.');
      return;
    }
    setValidationError(null);
    submitReview.mutate(parsed.data);
  };

  return (
    <Shell>
      <Card className="border-brand-800/10">
        <CardContent className="p-6 sm:p-8">
          <h1 className="text-xl font-medium text-brand-950">
            How was working with {professional.name}?
          </h1>
          <p className="mt-1.5 text-sm text-brand-900/65">
            {clientName ? `${clientName}, ` : ''}
            {professional.name} has asked you to review the work they did for
            you. It takes a minute, and it helps the next person choose.
          </p>

          <div className="mt-6 space-y-5">
            <div>
              <Label className="text-sm">Your rating</Label>
              <div className="mt-1.5">
                <StarInput value={rating} onChange={setRating} />
              </div>
            </div>

            <div>
              <Label htmlFor="invited-comment" className="text-sm">
                Your experience
              </Label>
              <Textarea
                id="invited-comment"
                value={comment}
                onChange={(event) => setComment(event.target.value)}
                rows={5}
                placeholder="What did they help you with? Were they clear about costs and easy to reach?"
                className="mt-1.5"
              />
              <p className="mt-1 text-xs text-brand-900/65">
                Please don&apos;t include confidential details of your case.
              </p>
            </div>

            {(validationError || submitReview.isError) && (
              <Alert variant="destructive">
                <AlertDescription>
                  {validationError ?? submitReview.error?.message}
                </AlertDescription>
              </Alert>
            )}

            <Button
              className="w-full"
              disabled={submitReview.isPending}
              onClick={submit}
            >
              {submitReview.isPending && (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              )}
              Submit review
            </Button>

            <p className="text-center text-xs text-brand-900/65">
              Your review is published under your first name and last initial.
              It is checked by our team before it appears.
            </p>
          </div>
        </CardContent>
      </Card>
    </Shell>
  );
}
