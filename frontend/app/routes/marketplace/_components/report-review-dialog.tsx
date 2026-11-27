/**
 * A professional flagging a review about them (spec §59).
 *
 * The copy carries the single most misunderstood rule in this feature:
 * **reporting does not take the review down.** The status becomes `reported`,
 * which is still public and still counts towards the rating. A professional who
 * expects a takedown and watches the review stay up will file a support ticket,
 * so the dialog says it plainly before they submit and again after.
 */

import { useState } from 'react';
import { CheckCircle2, Loader2 } from 'lucide-react';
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
import { Label } from '~/components/ui/label';
import { Textarea } from '~/components/ui/textarea';
import {
  REVIEW_REPORT_REASONS,
  useReportReviewMutation,
} from '~/features/marketplace';
import type { ReviewReportReason } from '~/lib/types/marketplace';
import { cn } from '~/lib/utils';

interface ReportReviewDialogProps {
  reviewId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function ReportReviewDialog({
  reviewId,
  open,
  onOpenChange,
}: Readonly<ReportReviewDialogProps>) {
  const reportReview = useReportReviewMutation();
  const [reason, setReason] = useState<ReviewReportReason | null>(null);
  const [note, setNote] = useState('');

  const handleOpenChange = (next: boolean) => {
    if (!next) {
      setReason(null);
      setNote('');
      reportReview.reset();
    }
    onOpenChange(next);
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-lg">
        {reportReview.isSuccess ? (
          <div className="py-4 text-center">
            <CheckCircle2
              className="mx-auto h-10 w-10 text-emerald-600"
              aria-hidden
            />
            <DialogTitle className="mt-4 text-lg">Report received</DialogTitle>
            <DialogDescription className="mt-2">
              Our team will look at it. The review stays visible in the meantime
              — reporting flags it for moderation rather than removing it.
            </DialogDescription>
            <DialogFooter className="mt-6 sm:justify-center">
              <Button onClick={() => handleOpenChange(false)}>Close</Button>
            </DialogFooter>
          </div>
        ) : (
          <>
            <DialogHeader>
              <DialogTitle>Report this review</DialogTitle>
              <DialogDescription>
                This flags the review for our moderation team. It stays visible
                on your profile, and continues to count towards your rating,
                until a moderator decides otherwise.
              </DialogDescription>
            </DialogHeader>

            <div className="space-y-4">
              <div>
                <Label className="text-sm">Why are you reporting it?</Label>
                <div className="mt-2 space-y-1.5">
                  {REVIEW_REPORT_REASONS.map((option) => (
                    <button
                      key={option.value}
                      type="button"
                      onClick={() => setReason(option.value)}
                      className={cn(
                        'w-full rounded-lg border px-3 py-2 text-left text-sm transition-colors duration-150',
                        reason === option.value
                          ? 'border-brand-800 bg-brand-800/5 text-brand-950'
                          : 'border-brand-800/15 text-brand-900/75 hover:border-brand-800/30'
                      )}
                    >
                      {option.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <Label htmlFor="report-note" className="text-sm">
                  Anything to add?
                </Label>
                <Textarea
                  id="report-note"
                  value={note}
                  onChange={(event) => setNote(event.target.value)}
                  rows={3}
                  placeholder="Optional context for the moderation team."
                  className="mt-1.5"
                />
                <p className="mt-1 text-xs text-brand-900/65">
                  Please don&apos;t include confidential client information.
                </p>
              </div>

              {reportReview.isError && (
                <Alert variant="destructive">
                  <AlertDescription>
                    {reportReview.error.message}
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
                disabled={!reason || reportReview.isPending}
                onClick={() =>
                  reason &&
                  reportReview.mutate({
                    id: reviewId,
                    reason,
                    note: note.trim() || undefined,
                  })
                }
              >
                {reportReview.isPending && (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                )}
                Report review
              </Button>
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
