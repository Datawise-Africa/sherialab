/**
 * Result pagination.
 *
 * Shaped like the case-search paginator so the two search surfaces feel like one
 * product, but on `brand-*` tokens rather than the raw `black/*` that page still
 * uses, and it hides itself entirely for a single page of results.
 */

import { Button } from '~/components/ui/button';
import { cn } from '~/lib/utils';

interface MarketplacePaginationProps {
  page: number;
  totalPages: number;
  isLoading?: boolean;
  onPageChange: (page: number) => void;
}

export function MarketplacePagination({
  page,
  totalPages,
  isLoading = false,
  onPageChange,
}: Readonly<MarketplacePaginationProps>) {
  if (totalPages <= 1) return null;

  const start = Math.max(1, page - 2);
  const end = Math.min(totalPages, page + 2);
  const pages = Array.from({ length: end - start + 1 }, (_, i) => start + i);

  const numberButton = (target: number) => (
    <Button
      key={target}
      variant="ghost"
      size="sm"
      onClick={() => onPageChange(target)}
      aria-current={page === target ? 'page' : undefined}
      className={cn(
        'h-8 w-8 p-0 transition-all duration-300',
        page === target
          ? 'bg-brand-800 text-brand-50 hover:bg-brand-800/90'
          : 'text-brand-900/65 hover:bg-brand-500/10 hover:text-brand-950'
      )}
    >
      {target}
    </Button>
  );

  return (
    <nav
      className="flex items-center justify-between pt-8"
      aria-label="Search results pages"
    >
      <Button
        variant="ghost"
        disabled={page <= 1 || isLoading}
        onClick={() => onPageChange(page - 1)}
        className="border border-brand-800/10 text-brand-900/65 transition-all duration-300 hover:bg-brand-500/10 hover:text-brand-950 disabled:opacity-30"
      >
        Previous
      </Button>

      <div className="flex items-center gap-1.5">
        {page > 3 && (
          <>
            {numberButton(1)}
            <span className="text-brand-900/30" aria-hidden>
              …
            </span>
          </>
        )}
        {pages.map(numberButton)}
        {page < totalPages - 2 && (
          <>
            <span className="text-brand-900/30" aria-hidden>
              …
            </span>
            {numberButton(totalPages)}
          </>
        )}
      </div>

      <Button
        variant="ghost"
        disabled={page >= totalPages || isLoading}
        onClick={() => onPageChange(page + 1)}
        className="border border-brand-800/10 text-brand-900/65 transition-all duration-300 hover:bg-brand-500/10 hover:text-brand-950 disabled:opacity-30"
      >
        Next
      </Button>
    </nav>
  );
}
