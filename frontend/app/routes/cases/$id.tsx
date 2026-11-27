/**
 * /cases/:id — standalone, focused case preview page.
 *
 * Opened in a new tab from the search/filter results ("View in new tab").
 * Previously that action redirected to the external Kenya Law source_url;
 * now we keep users in-product and render everything we pull for the
 * case here. The original Kenya Law source is still reachable as a
 * secondary link below.
 */

import {
  AlertCircle,
  ArrowLeft,
  Building,
  Copy,
  ExternalLink,
  MessageCircle,
  User,
} from 'lucide-react';
import { href, Link, useParams } from 'react-router';
import axios from 'axios';
import { LoadingIndicator } from '~/components/loading-indicator';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { useGetCaseQuery } from '~/features/search';
import { parseJudgment } from '~/lib/utils/judgment';
import { toastUtils } from '~/lib/utils/toast';
import { cn } from '~/lib/utils';
import type { SearchCase } from '~/lib/types/search';
import { formatLabel, formatFieldValue, isSafeUrl } from '~/lib/utils/text';
import {
  getCaseTitle,
  getCaseCitation,
  getCaseCourt,
  getCaseJudge,
  getCaseTags,
  getCaseContent,
  type CaseTag,
} from '~/lib/utils/search-case';
import { generateSEOTags } from '~/lib/utils/seo';

export function meta() {
  return generateSEOTags({
    title: 'Case Detail',
    description:
      'Full Kenyan court judgment — citation, court, judges, summary, and full text.',
  });
}

const TAG_DIMENSION_STYLE: Record<
  CaseTag['dimension'],
  { className: string; label: string }
> = {
  category: {
    className: 'bg-brand-500/10 text-brand-900/80 border border-brand-700/15',
    label: 'Category',
  },
  legal_domain: {
    className: 'bg-sky-500/10 text-sky-900/80 border border-sky-700/15',
    label: 'Legal Domain',
  },
  outcome: {
    className: 'bg-amber-500/10 text-amber-900/85 border border-amber-700/20',
    label: 'Outcome',
  },
};

function errorBody(err: unknown): { title: string; body: string } {
  if (axios.isAxiosError(err) && err.response?.status === 404) {
    return {
      title: 'Case not found',
      body: 'This case does not exist or is no longer available.',
    };
  }
  if (err instanceof Error) return { title: 'Error', body: err.message };
  return { title: 'Error', body: 'Failed to load this case.' };
}

function TopBar() {
  return (
    <header className="sticky top-0 z-10 flex items-center justify-between border-b border-brand-900/10 bg-white/90 px-4 py-3 backdrop-blur-sm sm:px-6">
      <Link to="/" className="group flex items-center gap-2.5">
        <img
          src="/logo-icon.png"
          alt="Sheria Lab"
          width={512}
          height={512}
          decoding="async"
          className="h-8 w-8 rounded-lg bg-brand-800 ring-1 ring-gold-400/25 transition-transform duration-300 group-hover:scale-105"
        />
        <span className="text-base font-light tracking-tight text-brand-950">
          Sheria <span className="font-bold text-gold-600">Lab</span>
        </span>
      </Link>
      {/* The page opens in its own tab, so it keeps a slim bar rather than the
          app rail — but "Back to search" was the only way out of it, which
          strands anyone who arrived from the homepage (CD3). */}
      <nav className="flex items-center gap-1">
        <Button
          asChild
          variant="ghost"
          size="sm"
          className="hidden text-brand-900/65 hover:bg-brand-500/10 hover:text-brand-950 sm:inline-flex"
        >
          <Link to="/chatbot">Ask Sheria Lab</Link>
        </Button>
        <Button
          asChild
          variant="ghost"
          size="sm"
          className="hidden text-brand-900/65 hover:bg-brand-500/10 hover:text-brand-950 sm:inline-flex"
        >
          <Link to="/constitution">Constitution</Link>
        </Button>
        <Button
          asChild
          variant="ghost"
          size="sm"
          className="text-brand-900/65 hover:bg-brand-500/10 hover:text-brand-950"
        >
          <Link to="/search">
            <ArrowLeft className="h-4 w-4" />
            <span className="hidden sm:inline">Legal research</span>
            <span className="sm:hidden">Search</span>
          </Link>
        </Button>
      </nav>
    </header>
  );
}

/**
 * The ruling, with its own numbering restored.
 *
 * Reading measure is capped and the type is a touch larger than the metadata
 * around it: this is the part of the page someone actually reads, and it was
 * rendering as a grey box of undifferentiated text (CD1).
 */
function JudgmentText({ text }: Readonly<{ text: string }>) {
  const blocks = parseJudgment(text);

  if (blocks.length === 0) {
    return (
      <p className="rounded-xl border border-brand-800/10 bg-white p-4 text-sm text-brand-900/70">
        No full text available for this case.
      </p>
    );
  }

  return (
    <div className="rounded-xl border border-brand-800/10 bg-white p-5 sm:p-6">
      <div className="max-w-[68ch] space-y-4">
        {blocks.map((block, index) => (
          <div
            key={`${block.marker ?? 'p'}-${index}`}
            className={cn(
              'flex gap-3 text-[15px] leading-7 text-brand-950/90',
              // Sub-points sit under their parent rather than beside it.
              block.level === 2 && 'ml-4 sm:ml-8'
            )}
          >
            {block.marker && (
              <span className="w-7 shrink-0 font-mono text-sm text-brand-700/70 tabular-nums">
                {block.marker}
              </span>
            )}
            <p className={cn('min-w-0', !block.marker && 'pl-0')}>
              {block.text}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}

function CaseActions({
  data,
  sourceUrl,
}: Readonly<{ data: SearchCase; sourceUrl: string | null }>) {
  const citation = getCaseCitation(data);
  const title = getCaseTitle(data);

  const copyCitation = async () => {
    // `navigator.clipboard` is unavailable over plain http on some browsers
    // and inside sandboxed frames, so a failure here is expected rather than
    // exceptional — say so instead of appearing to have copied.
    try {
      await globalThis.navigator?.clipboard?.writeText(`${title} ${citation}`);
      toastUtils.success('Citation copied');
    } catch {
      toastUtils.error(
        'Could not copy the citation',
        'Your browser blocked clipboard access — select the citation above instead.'
      );
    }
  };

  const askHref = `${href('/chatbot')}?q=${encodeURIComponent(
    `About ${title} (${citation}): `
  )}`;

  return (
    <div className="mb-6 flex flex-wrap gap-2">
      <Button
        variant="outline"
        onClick={copyCitation}
        className="border-brand-800/15 text-brand-900"
      >
        <Copy className="h-4 w-4" />
        Copy citation
      </Button>

      <Button
        asChild
        variant="outline"
        className="border-brand-800/15 text-brand-900"
      >
        <Link to={askHref}>
          <MessageCircle className="h-4 w-4" />
          Ask Sheria Lab about this case
        </Link>
      </Button>

      {sourceUrl && (
        <Button
          asChild
          variant="outline"
          className="border-brand-800/15 text-brand-900"
        >
          <a href={sourceUrl} target="_blank" rel="noreferrer">
            <ExternalLink className="h-4 w-4" />
            Original on Kenya Law
          </a>
        </Button>
      )}
    </div>
  );
}

function CaseBody({ data }: Readonly<{ data: SearchCase }>) {
  const sourceUrl =
    data.source_url && isSafeUrl(data.source_url) ? data.source_url : null;

  const metaItems: {
    label: string;
    value: string;
    icon?: typeof Building;
    mono?: boolean;
  }[] = [
    { label: 'Citation', value: getCaseCitation(data), mono: true },
    { label: 'Court', value: getCaseCourt(data), icon: Building },
    { label: 'Year', value: data.year ? String(data.year) : '—' },
    { label: 'Judges', value: getCaseJudge(data), icon: User },
  ];

  return (
    <article className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Title */}
      <div className="mb-6">
        <span className="mb-3 inline-flex items-center gap-1.5 rounded-full border border-brand-700/15 bg-brand-500/10 px-3 py-1 text-[11px] font-medium uppercase tracking-wider text-brand-800/80">
          <Building className="h-3 w-3" />
          Court Judgment
        </span>
        <h1 className="text-2xl font-light leading-snug text-brand-950 sm:text-3xl">
          {getCaseTitle(data)}
        </h1>
      </div>

      {/* Key metadata — one card per fact */}
      <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {metaItems.map((item) => (
          <div
            key={item.label}
            className="rounded-xl border border-brand-800/10 bg-white p-3 shadow-sm shadow-brand-950/[0.02]"
          >
            <p className="mb-1 text-[10px] font-medium uppercase tracking-wider text-brand-900/65">
              {item.label}
            </p>
            <p
              className={`flex items-center gap-1 leading-snug text-brand-950/90 ${
                item.mono ? 'font-mono text-xs' : 'text-sm'
              }`}
            >
              {item.icon && (
                <item.icon className="h-3.5 w-3.5 shrink-0 text-brand-700/50" />
              )}
              <span className="min-w-0 break-words">{item.value}</span>
            </p>
          </div>
        ))}
      </div>

      {/* Something to do with the case. Until now the page was read-only:
          no way to take the citation, no way to ask about it, and the footer
          advertised "Saved Cases" with nowhere to save one from (CD2). */}
      <CaseActions data={data} sourceUrl={sourceUrl} />

      {getCaseTags(data).length > 0 && (
        <div className="mb-6 flex flex-wrap gap-2">
          {getCaseTags(data).map((tag) => {
            const style = TAG_DIMENSION_STYLE[tag.dimension];
            return (
              <Badge
                key={`${tag.dimension}-${tag.label}`}
                variant="secondary"
                title={style.label}
                className={style.className}
              >
                <span className="mr-1 text-[10px] uppercase tracking-wider opacity-60">
                  {style.label}
                </span>
                {tag.label}
              </Badge>
            );
          })}
        </div>
      )}

      <section className="mb-6">
        <h2 className="mb-3 text-xs font-medium uppercase tracking-wider text-brand-900/65">
          Full Text
        </h2>
        <JudgmentText text={getCaseContent(data)} />
      </section>

      <section className="mb-6">
        <h2 className="mb-2 text-xs font-medium uppercase tracking-wider text-brand-900/65">
          All Fields
        </h2>
        <div className="space-y-3 rounded-xl border border-brand-800/10 bg-white p-4">
          {Object.entries(data)
            .filter(
              ([, value]) =>
                value !== undefined && value !== null && value !== ''
            )
            .map(([key, value]) => (
              <div key={key} className="text-sm">
                <p className="mb-1 text-xs font-medium uppercase tracking-wider text-brand-900/65">
                  {formatLabel(key)}
                </p>
                {key === 'source_url' &&
                typeof value === 'string' &&
                isSafeUrl(value) ? (
                  <a
                    href={value}
                    target="_blank"
                    rel="noreferrer"
                    className="break-all text-brand-800 underline decoration-brand-700/30 transition-all duration-200 hover:decoration-brand-700"
                  >
                    {value}
                  </a>
                ) : (
                  <p className="leading-relaxed whitespace-pre-wrap break-words text-brand-950/85">
                    {formatFieldValue(value)}
                  </p>
                )}
              </div>
            ))}
        </div>
      </section>
    </article>
  );
}

export default function CasePage() {
  const { id } = useParams();
  const caseQuery = useGetCaseQuery(id ?? null);

  return (
    <div className="min-h-screen bg-brand-50/40 text-brand-950">
      <TopBar />

      {caseQuery.isLoading && (
        <div className="flex items-center justify-center py-24">
          <LoadingIndicator />
        </div>
      )}

      {caseQuery.isError && (
        <div className="mx-auto max-w-2xl px-4 py-24 text-center">
          <AlertCircle className="mx-auto mb-4 h-10 w-10 text-brand-900/30" />
          <h1 className="mb-1 text-lg font-semibold text-brand-950">
            {errorBody(caseQuery.error).title}
          </h1>
          <p className="mb-6 text-sm text-brand-900/65">
            {errorBody(caseQuery.error).body}
          </p>
          <Button
            asChild
            className="bg-brand-700 text-white hover:bg-brand-800"
          >
            <Link to="/search">Back to search</Link>
          </Button>
        </div>
      )}

      {caseQuery.data && <CaseBody data={caseQuery.data} />}
    </div>
  );
}
