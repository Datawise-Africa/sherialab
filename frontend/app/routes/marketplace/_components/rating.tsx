/**
 * Rating display (spec §60) and the verification badge (spec §70, §71).
 *
 * Both carry a rule that is easy to break by accident:
 *
 * - A professional with **no reviews yet** must not read as a bad one. An empty
 *   rating shows "No reviews yet", never "0.0 ★" — a new advocate is unrated,
 *   not poorly rated.
 * - The verified badge means the platform checked their credentials. It must
 *   never be captioned as "best", "top" or "recommended": these are regulated
 *   professionals and the wrong word there is a misrepresentation.
 */

import { Star, BadgeCheck } from 'lucide-react';
import { cn } from '~/lib/utils';

interface RatingProps {
  /** Backend sends decimals as strings — parsed here, at the display boundary. */
  rating: string | number;
  reviewCount: number;
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}

const SIZES = {
  sm: { star: 'h-3.5 w-3.5', value: 'text-sm', count: 'text-xs' },
  md: { star: 'h-4 w-4', value: 'text-base', count: 'text-sm' },
  lg: { star: 'h-5 w-5', value: 'text-xl', count: 'text-sm' },
} as const;

export function Rating({
  rating,
  reviewCount,
  size = 'md',
  className,
}: Readonly<RatingProps>) {
  const styles = SIZES[size];
  const value = typeof rating === 'string' ? Number.parseFloat(rating) : rating;

  if (!reviewCount) {
    return (
      <span className={cn('text-brand-900/65', styles.count, className)}>
        No reviews yet
      </span>
    );
  }

  return (
    <span className={cn('flex items-center gap-1.5', className)}>
      <Star
        className={cn(styles.star, 'fill-gold-400 text-gold-400')}
        aria-hidden
      />
      <span className={cn('font-medium text-brand-950', styles.value)}>
        {value.toFixed(1)}
      </span>
      <span className={cn('text-brand-900/65', styles.count)}>
        ({reviewCount} {reviewCount === 1 ? 'review' : 'reviews'})
      </span>
    </span>
  );
}

/** The five-star row used inside review cards, where the number alone is thin. */
export function StarRow({
  rating,
  className,
}: Readonly<{ rating: number; className?: string }>) {
  return (
    <span
      className={cn('flex items-center gap-0.5', className)}
      aria-label={`${rating} out of 5 stars`}
    >
      {[1, 2, 3, 4, 5].map((star) => (
        <Star
          key={star}
          className={cn(
            'h-3.5 w-3.5',
            star <= rating
              ? 'fill-gold-400 text-gold-400'
              : 'fill-brand-200/40 text-brand-300/50'
          )}
          aria-hidden
        />
      ))}
    </span>
  );
}

export function VerifiedBadge({
  size = 'md',
  className,
}: Readonly<{ size?: 'sm' | 'md'; className?: string }>) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full border border-brand-500/20 bg-brand-500/10 font-medium text-brand-800',
        size === 'sm' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs',
        className
      )}
      // Says what the badge actually attests to. Deliberately not "recommended".
      title="Credentials verified by Sheria Lab"
    >
      <BadgeCheck
        className={cn(size === 'sm' ? 'h-3 w-3' : 'h-3.5 w-3.5')}
        aria-hidden
      />
      Verified
    </span>
  );
}
