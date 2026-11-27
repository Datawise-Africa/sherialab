/**
 * Constitution of Kenya — searchable, filterable article browser.
 *
 * Everything on this page is served live from the ConstitutionProvision
 * table (the same rows that ground the chatbot's constitutional answers):
 * full-text search across titles and article text, chapter filtering from
 * real facets, and expandable full-text reading per article.
 */

import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router';
import {
  ArrowRight,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Landmark,
  MessageCircle,
  Search,
  X,
} from 'lucide-react';
import { Button } from '~/components/ui/button';
import {
  useConstitutionSearch,
  usePlatformStats,
} from '~/features/constitution';
import type { ConstitutionArticle } from '~/features/constitution';
import { generateSEOTags } from '~/lib/utils/seo';

export function meta() {
  return generateSEOTags({
    title: 'Constitution of Kenya — Sheria Lab',
    description:
      'Search and browse the Constitution of Kenya, 2010 — every article, live and in full, with chapter filters.',
  });
}

const PAGE_SIZE = 12;

function useDebouncedValue<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}

function ArticleCard({ article }: { article: ConstitutionArticle }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <article className="group rounded-2xl border border-brand-800/10 bg-white p-5 transition-all duration-300 hover:border-gold-500/40 hover:shadow-xl sm:rounded-3xl sm:p-6">
      <div className="mb-3 flex items-start justify-between gap-4">
        <div className="flex items-baseline gap-2.5 sm:gap-3">
          <span className="text-2xl font-black tabular-nums text-gold-600 sm:text-3xl">
            {article.article_number}
          </span>
          <h2 className="text-base font-semibold leading-snug text-brand-950 sm:text-lg">
            {article.title}
          </h2>
        </div>
      </div>
      {article.chapter && (
        <p className="mb-3 text-xs font-medium uppercase tracking-wider text-brand-900/65">
          {article.chapter}
        </p>
      )}
      <p
        className={`whitespace-pre-line text-sm leading-relaxed text-brand-900/75 ${
          expanded ? '' : 'line-clamp-4'
        }`}
      >
        {article.text}
      </p>
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-brand-700 transition-colors hover:text-gold-600"
      >
        {expanded ? 'Show less' : 'Read the full article'}
        <ChevronDown
          className={`h-4 w-4 transition-transform duration-300 ${
            expanded ? 'rotate-180' : ''
          }`}
        />
      </button>
    </article>
  );
}

export default function ConstitutionPage() {
  const [query, setQuery] = useState('');
  const [chapter, setChapter] = useState<string | null>(null);
  const [page, setPage] = useState(1);

  const debouncedQuery = useDebouncedValue(query.trim(), 300);

  // New search or filter → back to page 1.
  useEffect(() => {
    setPage(1);
  }, [debouncedQuery, chapter]);

  const params = useMemo(
    () => ({
      q: debouncedQuery || undefined,
      chapter: chapter ?? undefined,
      page,
      page_size: PAGE_SIZE,
    }),
    [debouncedQuery, chapter, page]
  );

  const { data, isLoading, isFetching } = useConstitutionSearch(params);
  const { data: stats } = usePlatformStats();

  const articles = data?.results ?? [];
  const pagination = data?.pagination;
  const chapters = data?.facets?.chapters ?? [];

  return (
    <div className="min-h-screen bg-brand-50">
      {/* Header — navy, consistent with the brand's dark surfaces */}
      <section className="relative overflow-hidden bg-brand-950 px-4 py-12 text-brand-50 sm:px-6 sm:py-16 lg:px-8">
        <div className="absolute inset-0" aria-hidden>
          <div className="absolute -top-24 right-[10%] h-72 w-72 rounded-full bg-gold-400/10 blur-3xl" />
        </div>
        <div className="relative mx-auto max-w-7xl">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-gold-400/25 bg-gold-400/10 px-3 py-1.5 sm:px-4">
            <Landmark className="h-4 w-4 text-gold-300" />
            <span className="text-[11px] font-medium uppercase tracking-wider text-gold-200 sm:text-xs">
              The supreme law of the Republic
            </span>
          </div>
          <h1 className="text-3xl font-light sm:text-5xl">
            The Constitution of Kenya
          </h1>
          <p className="mt-3 max-w-2xl text-sm text-brand-100/70 sm:text-base">
            {stats?.constitution_articles
              ? `All ${stats.constitution_articles} articles, searchable in full`
              : 'Every article, searchable in full'}{' '}
            — the same text Sheria Lab cites when it answers your questions.
          </p>
        </div>
      </section>
      <div className="h-px bg-gradient-to-r from-transparent via-gold-400/60 to-transparent" />

      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
        {/* Search + chapter filters */}
        <div className="sticky top-16 z-20 -mx-4 mb-6 border-b border-brand-800/10 bg-brand-50/95 px-4 py-3 backdrop-blur sm:-mx-6 sm:mb-8 sm:px-6 sm:py-4 lg:-mx-8 lg:px-8 lg:top-20">
          <div className="relative mb-3 max-w-xl sm:mb-4">
            <Search className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-brand-900/65" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search an article, a right, a word — try “arrested” or 49"
              className="w-full rounded-2xl border border-brand-800/15 bg-white py-3.5 pl-12 pr-10 text-brand-950 shadow-sm outline-none transition-all placeholder:text-brand-900/65 focus:border-gold-500/50 focus:ring-2 focus:ring-gold-400/30"
            />
            {query && (
              <button
                type="button"
                onClick={() => setQuery('')}
                className="absolute right-3 top-1/2 -translate-y-1/2 rounded-full p-1 text-brand-900/65 transition-colors hover:bg-brand-100 hover:text-brand-900"
                aria-label="Clear search"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          {/* Chapter chips — horizontal scroll strip on mobile (keeps the
              sticky bar compact), wraps freely from sm up. */}
          <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0 sm:pb-0">
            <button
              type="button"
              onClick={() => setChapter(null)}
              className={`shrink-0 whitespace-nowrap rounded-full border px-3.5 py-1.5 text-xs font-medium transition-all duration-200 ${
                chapter === null
                  ? 'border-brand-950 bg-brand-950 text-brand-50'
                  : 'border-brand-800/15 bg-white text-brand-900/70 hover:border-brand-800/35'
              }`}
            >
              All chapters
            </button>
            {chapters.map((c) => (
              <button
                key={c.value}
                type="button"
                onClick={() =>
                  setChapter((cur) => (cur === c.value ? null : c.value))
                }
                className={`shrink-0 whitespace-nowrap rounded-full border px-3.5 py-1.5 text-xs font-medium transition-all duration-200 ${
                  chapter === c.value
                    ? 'border-gold-500 bg-gold-400 text-brand-950'
                    : 'border-brand-800/15 bg-white text-brand-900/70 hover:border-gold-500/40'
                }`}
              >
                {c.value}
                <span className="ml-1.5 text-[10px] opacity-60">{c.count}</span>
              </button>
            ))}
          </div>
        </div>

        {/* Result meta */}
        <div className="mb-6 flex items-center justify-between text-sm text-brand-900/65">
          <p aria-live="polite">
            {pagination
              ? `${pagination.total.toLocaleString()} article${
                  pagination.total === 1 ? '' : 's'
                }${debouncedQuery ? ` matching “${debouncedQuery}”` : ''}${
                  chapter ? ` in ${chapter}` : ''
                }`
              : 'Loading articles…'}
          </p>
          {isFetching && !isLoading && (
            <span className="text-xs text-brand-900/65">Updating…</span>
          )}
        </div>

        {/* Articles */}
        {isLoading ? (
          <div className="grid gap-4 sm:gap-6 md:grid-cols-2">
            {Array.from({ length: 6 }, (_, i) => (
              <div
                key={`skeleton-${i}`}
                className="h-52 animate-pulse rounded-3xl border border-brand-800/10 bg-brand-100/60"
              />
            ))}
          </div>
        ) : articles.length === 0 ? (
          <div className="rounded-3xl border border-brand-800/10 bg-white p-12 text-center">
            <Landmark className="mx-auto mb-4 h-10 w-10 text-brand-900/25" />
            <h2 className="mb-2 text-lg font-semibold text-brand-950">
              No articles match that search
            </h2>
            <p className="mx-auto mb-6 max-w-md text-sm text-brand-900/65">
              Try a different word, an article number, or clear the chapter
              filter — or ask Sheria Lab, which searches meaning rather than
              exact words.
            </p>
            <Link to="/chatbot">
              <Button className="rounded-xl bg-gold-400 font-semibold text-brand-950 hover:bg-gold-300">
                <MessageCircle className="mr-2 h-4 w-4" />
                Ask Sheria Lab instead
              </Button>
            </Link>
          </div>
        ) : (
          <div className="grid gap-4 sm:gap-6 md:grid-cols-2">
            {articles.map((article) => (
              <ArticleCard key={article.id} article={article} />
            ))}
          </div>
        )}

        {/* Pagination */}
        {pagination && pagination.total_pages > 1 && (
          <div className="mt-10 flex items-center justify-center gap-4">
            <Button
              variant="outline"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="rounded-xl border-brand-800/20"
            >
              <ChevronLeft className="mr-1 h-4 w-4" />
              Previous
            </Button>
            <span className="text-sm tabular-nums text-brand-900/65">
              Page {pagination.page} of {pagination.total_pages}
            </span>
            <Button
              variant="outline"
              disabled={page >= pagination.total_pages}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-xl border-brand-800/20"
            >
              Next
              <ChevronRight className="ml-1 h-4 w-4" />
            </Button>
          </div>
        )}

        {/* Bridge to the assistant */}
        <div className="mt-16 overflow-hidden rounded-3xl bg-brand-950 p-8 text-center sm:p-12">
          <h2 className="mb-3 text-2xl font-light text-brand-50 sm:text-3xl">
            Not sure which article applies to{' '}
            <span className="font-bold text-gold-400">your situation?</span>
          </h2>
          <p className="mx-auto mb-6 max-w-xl text-sm text-brand-100/70">
            Describe it in plain language — Sheria Lab reads the Constitution
            and decided cases, then answers with the citations shown.
          </p>
          <Link to="/chatbot">
            <Button className="group rounded-2xl bg-gold-400 px-8 py-6 font-semibold text-brand-950 transition-all duration-300 hover:scale-105 hover:bg-gold-300">
              Ask Sheria Lab
              <ArrowRight className="ml-2 h-4 w-4 transition-transform duration-300 group-hover:translate-x-1" />
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
