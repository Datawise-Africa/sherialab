import { ExternalLink, Loader2 } from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Sheet, SheetContent, SheetTitle } from '~/components/ui/sheet';
import { useLegalSource } from '~/features/research';
import type { LegalSearchResult } from '~/lib/types/research';

export function SourceReader({
  source,
  onClose,
}: Readonly<{
  source: LegalSearchResult | null;
  onClose: () => void;
}>) {
  const detail = useLegalSource(
    source?.source_type ?? null,
    source?.id ?? null
  );
  const item = detail.data ?? source;

  return (
    <Sheet open={Boolean(source)} onOpenChange={(open) => !open && onClose()}>
      <SheetContent
        side="right"
        className="w-full overflow-y-auto p-0 sm:max-w-2xl"
      >
        <SheetTitle className="sr-only">Legal source reader</SheetTitle>
        {item && (
          <>
            <header className="sticky top-0 z-10 border-b border-brand-900/10 bg-white/95 px-6 py-5 backdrop-blur">
              <p className="text-xs font-semibold uppercase tracking-wider text-gold-700">
                {item.source_type}
              </p>
              <h2 className="mt-1 pr-8 text-xl font-semibold text-brand-950">
                {item.title}
              </h2>
              <p className="mt-1 font-mono text-xs text-brand-900/65">
                {item.citation}
              </p>
              {item.source_url && (
                <a href={item.source_url} target="_blank" rel="noreferrer">
                  <Button size="sm" variant="outline" className="mt-3">
                    <ExternalLink className="mr-1 h-3.5 w-3.5" />
                    Open official source
                  </Button>
                </a>
              )}
            </header>
            <div className="px-6 py-6">
              {detail.isLoading ? (
                <div className="flex items-center gap-2 text-sm text-brand-900/65">
                  <Loader2 className="h-4 w-4 animate-spin" /> Loading full
                  text…
                </div>
              ) : detail.isError ? (
                <p className="text-sm text-red-700">
                  The full source could not be loaded.
                </p>
              ) : (
                <pre className="whitespace-pre-wrap font-sans text-sm leading-7 text-brand-950/85">
                  {item.content || item.snippet}
                </pre>
              )}
            </div>
          </>
        )}
      </SheetContent>
    </Sheet>
  );
}
