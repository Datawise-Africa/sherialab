import { Button } from '~/components/ui/button';

interface SearchPaginationProps {
  page: number;
  totalPages: number;
  isLoading: boolean;
  onPageChange: (page: number) => void;
}

export function SearchPagination({
  page,
  totalPages,
  isLoading,
  onPageChange,
}: Readonly<SearchPaginationProps>) {
  const start = Math.max(1, page - 2);
  const end = Math.min(totalPages, page + 2);
  const pages: number[] = [];
  for (let i = start; i <= end; i++) {
    pages.push(i);
  }

  return (
    <div className="flex items-center justify-between pt-6 pb-2">
      <Button
        variant="ghost"
        disabled={page <= 1 || isLoading}
        onClick={() => onPageChange(page - 1)}
        className="border border-black/10 text-black/60 hover:text-black hover:bg-black/5 disabled:opacity-30 transition-all duration-300"
      >
        Previous
      </Button>
      <div className="flex items-center gap-2">
        {page > 3 && (
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => onPageChange(1)}
              className="w-8 h-8 p-0 transition-all duration-300 text-black/60 hover:text-black hover:bg-black/5"
            >
              1
            </Button>
            <span className="text-black/60">...</span>
          </>
        )}

        {pages.map((pageNum) => (
          <Button
            key={pageNum}
            variant="ghost"
            size="sm"
            onClick={() => onPageChange(pageNum)}
            className={`w-8 h-8 p-0 transition-all duration-300 ${
              page === pageNum
                ? 'bg-black text-white hover:bg-black/90'
                : 'text-black/60 hover:text-black hover:bg-black/5'
            }`}
          >
            {pageNum}
          </Button>
        ))}

        {page < totalPages - 2 && (
          <>
            <span className="text-black/60">...</span>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => onPageChange(totalPages)}
              className="w-8 h-8 p-0 transition-all duration-300 text-black/60 hover:text-black hover:bg-black/5"
            >
              {totalPages}
            </Button>
          </>
        )}
      </div>
      <Button
        variant="ghost"
        disabled={page >= totalPages || isLoading}
        onClick={() => onPageChange(page + 1)}
        className="border border-black/10 text-black/60 hover:text-black hover:bg-black/5 disabled:opacity-30 transition-all duration-300"
      >
        Next
      </Button>
    </div>
  );
}
