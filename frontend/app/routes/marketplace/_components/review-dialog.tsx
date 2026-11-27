/**
 * Leaving and editing a review (spec §55, §56).
 *
 * The engagement comes from the eligible list rather than being typed, because
 * the backend reads the professional off the request row — there is no way to
 * aim a rating at someone you never dealt with, and the form shouldn't imply
 * otherwise by asking who it's for.
 *
 * Reviews publish immediately. The copy says so rather than implying a
 * moderation queue that would delay it.
 */

import { useState } from 'react';
import { CheckCircle2, Loader2, Star } from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Button } from '~/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '~/components/ui/dialog';
import { Textarea } from '~/components/ui/textarea';
import { Label } from '~/components/ui/label';
import {
  useCreateReviewMutation,
  useUpdateReviewMutation,
} from '~/features/marketplace';
import { reviewSchema } from '~/lib/schema/marketplace.schema';
import { cn } from '~/lib/utils';

const RATING_LABELS: Record<number, string> = {
  1: 'Poor',
  2: 'Below expectations',
  3: 'Satisfactory',
  4: 'Good',
  5: 'Excellent',
};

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
                'h-7 w-7 transition-colors duration-150',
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

interface ReviewDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  professionalName: string;
  /** Present when leaving a new review. */
  legalRequestId?: string;
  /** Present when editing an existing one. */
  reviewId?: string;
  initialRating?: number;
  initialComment?: string;
}

export function ReviewDialog({
  open,
  onOpenChange,
  professionalName,
  legalRequestId,
  reviewId,
  initialRating = 0,
  initialComment = '',
}: Readonly<ReviewDialogProps>) {
  const isEditing = Boolean(reviewId);
  const createReview = useCreateReviewMutation();
  const updateReview = useUpdateReviewMutation();

  const [rating, setRating] = useState(initialRating);
  const [comment, setComment] = useState(initialComment);
  const [validationError, setValidationError] = useState<string | null>(null);

  const mutation = isEditing ? updateReview : createReview;

  const handleOpenChange = (next: boolean) => {
    if (!next) {
      setRating(initialRating);
      setComment(initialComment);
      setValidationError(null);
      createReview.reset();
      updateReview.reset();
    }
    onOpenChange(next);
  };

  const submit = () => {
    const parsed = reviewSchema.safeParse({ rating, comment });
    if (!parsed.success) {
      setValidationError(parsed.error.issues[0]?.message ?? 'Check the form.');
      return;
    }
    setValidationError(null);

    if (isEditing && reviewId) {
      updateReview.mutate({ id: reviewId, ...parsed.data });
      return;
    }
    if (legalRequestId) {
      createReview.mutate({
        legal_request: legalRequestId,
        ...parsed.data,
      });
    }
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-lg">
        {mutation.isSuccess ? (
          <div className="py-4 text-center">
            <CheckCircle2
              className="mx-auto h-10 w-10 text-emerald-600"
              aria-hidden
            />
            <DialogTitle className="mt-4 text-lg">
              {isEditing ? 'Review updated' : 'Review published'}
            </DialogTitle>
            <DialogDescription className="mt-2">
              It is live on {professionalName}&apos;s profile. You can edit or
              remove it at any time from your reviews.
            </DialogDescription>
            <DialogFooter className="mt-6 sm:justify-center">
              <Button onClick={() => handleOpenChange(false)}>Done</Button>
            </DialogFooter>
          </div>
        ) : (
          <>
            <DialogHeader>
              <DialogTitle>
                {isEditing ? 'Edit your review' : `Review ${professionalName}`}
              </DialogTitle>
              <DialogDescription>
                Your review publishes straight away. It shows your first name
                and last initial — never the details of your matter.
              </DialogDescription>
            </DialogHeader>

            <div className="space-y-4">
              <div>
                <Label className="text-sm">Rating</Label>
                <div className="mt-1.5">
                  <StarInput value={rating} onChange={setRating} />
                </div>
              </div>

              <div>
                <Label htmlFor="review-comment" className="text-sm">
                  Your experience
                </Label>
                <Textarea
                  id="review-comment"
                  value={comment}
                  onChange={(event) => setComment(event.target.value)}
                  rows={5}
                  placeholder="How did they handle your matter? Were they clear about costs and easy to reach?"
                  className="mt-1.5"
                />
                <p className="mt-1 text-xs text-brand-900/65">
                  Please don&apos;t include confidential details of your case.
                </p>
              </div>

              {(validationError || mutation.isError) && (
                <Alert variant="destructive">
                  <AlertDescription>
                    {validationError ?? mutation.error?.message}
                  </AlertDescription>
                </Alert>
              )}
            </div>

            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => handleOpenChange(false)}
              >
                Cancel
              </Button>
              <Button
                type="button"
                onClick={submit}
                disabled={mutation.isPending}
              >
                {mutation.isPending && (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                )}
                {isEditing ? 'Save changes' : 'Publish review'}
              </Button>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
