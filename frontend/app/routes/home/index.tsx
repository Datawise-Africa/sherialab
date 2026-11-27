import { useState, useEffect } from 'react';
import { href, Link } from 'react-router';
import {
  Search,
  MessageCircle,
  ArrowRight,
  Gavel,
  Landmark,
  Scale,
  Building2,
  ShieldCheck,
} from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Badge } from '~/components/ui/badge';
import { useAuthStore } from '~/features/auth';
import {
  useConstitutionSearch,
  usePlatformStats,
} from '~/features/constitution';
import type { SearchCase } from '~/lib/types/search';
import { useFeatures } from '~/lib/features';
import { generateSEOTags } from '~/lib/utils/seo';
import {
  getCaseTitle,
  getCaseCitation,
  getCaseCourt,
} from '~/lib/utils/search-case';
import { pickText } from '~/lib/utils/text';
import { djangoFetch } from '~/lib/auth/api.server';
import type { PlatformStats } from '~/features/constitution/queries';
import type { Route } from './+types/index';

export function meta() {
  return generateSEOTags({
    title: 'Sheria Lab \u2014 Kenyan Legal Intelligence',
    description:
      'AI-powered legal research for exploring Kenyan case law and legal questions.',
  });
}

const dedupeFacetValues = <T extends { value: string; count: number }>(
  items: T[]
) => {
  const deduped = new Map<string, T>();
  items.forEach((item) => {
    const key = item.value.trim().toLowerCase();
    const existing = deduped.get(key);
    if (!existing || item.count > existing.count) {
      deduped.set(key, item);
    }
  });
  return Array.from(deduped.values());
};

/**
 * Scattered rings behind the closing CTA.
 *
 * These were `Math.random()` in render, which is *the* hydration mismatch on
 * this page: the server picks ten positions, the client picks ten different
 * ones, React finds every `style` attribute changed and gives up on patching
 * the tree ("This won't be patched up"). Fixed positions look identical and
 * hydrate cleanly.
 */
const decorativeRings = [
  { left: 6, top: 12 },
  { left: 27, top: 68 },
  { left: 41, top: 24 },
  { left: 58, top: 81 },
  { left: 73, top: 9 },
  { left: 12, top: 47 },
  { left: 88, top: 58 },
  { left: 34, top: 92 },
  { left: 66, top: 38 },
  { left: 94, top: 20 },
];

/**
 * The hero's numbers and cases, fetched on the server.
 *
 * These used to arrive from the browser after the page had painted, so the
 * stats read "—" and the case column was empty until they landed — the two
 * remaining layout shifts on this page (L3). The server can call Django
 * directly now, so they are in the first paint instead.
 *
 * A failure here must not take the homepage down: the marketing copy is the
 * point of the page, and the numbers are decoration around it.
 */
export async function loader() {
  // Quiet degradation is right for the marketing page — it must not 500
  // because a stat is unavailable — but a silent `null` also hid a wrong URL
  // for a whole pass. A failed status gets logged on the server; the page
  // still renders.
  const json = (path: string) =>
    djangoFetch(path, { signal: AbortSignal.timeout(4000) })
      .then((r: Response) => {
        if (r.ok) return r.json();
        console.error(`[home loader] ${path} → ${r.status}`);
        return null;
      })
      .catch((error: unknown) => {
        console.error(`[home loader] ${path} failed`, error);
        return null;
      });

  // One case-search request supplies the preview, recent cases and facets.
  // Previously the homepage sent three separate case-search requests, one
  // ordered randomly in PostgreSQL, delaying the complete server-rendered HTML.
  const [stats, casePreview] = await Promise.all([
    json('/api/chatbot/stats/'),
    json('/api/chatbot/search/cases/?page=1&page_size=12&sort=newest'),
  ]);
  const heroPool = casePreview;
  const recent = casePreview;
  const facets = casePreview;

  const positive = (
    rows: Array<{ value: string; count: number }> | undefined
  ) => (rows ?? []).filter((row) => row.count > 0);

  return {
    stats: stats as PlatformStats | null,
    heroPool: (heroPool?.results ?? []) as SearchCase[],
    recentCases: (recent?.results ?? []).slice(0, 4) as SearchCase[],
    legalDomains: positive(facets?.facets?.legal_domains).slice(0, 6) as Array<{
      value: string;
      count: number;
    }>,
    courts: dedupeFacetValues(positive(facets?.facets?.courts)).slice(
      0,
      6
    ) as Array<{ value: string; count: number }>,
    totalCases: (facets?.pagination?.total ?? 0) as number,
  };
}

export default function Landing({ loaderData }: Route.ComponentProps) {
  const { marketplace } = useFeatures();
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  // Straight from the loader — no state, because nothing updates these after
  // the document arrives. They were `useState` only because a client fetch
  // used to fill them in.
  const liveRecentCases = loaderData?.recentCases ?? [];
  const heroPool = loaderData?.heroPool ?? [];
  const liveLegalDomains = loaderData?.legalDomains ?? [];
  const liveCourts = loaderData?.courts ?? [];
  const liveTotals = { totalCases: loaderData?.totalCases ?? 0 };

  // The loader's copy is the initial data, so `stats` is never undefined on
  // first render and the numbers do not start as em dashes.
  const { data: stats } = usePlatformStats(loaderData?.stats ?? undefined);
  const { data: constitutionPreview } = useConstitutionSearch({
    page_size: 3,
  });

  // Hero cards rotate through the fetched pool so returning visitors (and a
  // demo audience) see different real cases over time.
  const [heroCardOffset, setHeroCardOffset] = useState(0);
  useEffect(() => {
    if (heroPool.length <= 3) return;
    const interval = setInterval(
      () => setHeroCardOffset((o) => (o + 3) % heroPool.length),
      7000
    );
    return () => clearInterval(interval);
  }, [heroPool.length]);

  const heroCases =
    heroPool.length > 0
      ? Array.from(
          { length: Math.min(3, heroPool.length) },
          (_, i) => heroPool[(heroCardOffset + i) % heroPool.length]
        )
      : [];

  // The client fetch that used to fill these in is gone: everything it
  // produced now arrives with the document. Keeping it would re-request the
  // same four endpoints from the browser and re-render the page around them.

  return (
    <div className="min-h-screen bg-brand-50 text-brand-950 overflow-x-hidden">
      {/* Hero — deep navy, from the brand mark: authority, not decoration */}
      <section className="relative overflow-hidden bg-brand-950 text-brand-50">
        {/* Ambient glow + watermark */}
        <div className="absolute inset-0" aria-hidden>
          <div className="absolute -top-40 right-[-12%] h-[36rem] w-[36rem] rounded-full bg-gold-400/10 blur-3xl" />
          <div className="absolute bottom-[-25%] left-[-10%] h-[30rem] w-[30rem] rounded-full bg-brand-500/25 blur-3xl" />
          <img
            src="/logo-icon.png"
            alt=""
            className="absolute right-[-5rem] top-1/2 w-[30rem] -translate-y-1/2 rotate-6 opacity-[0.05] select-none pointer-events-none hidden lg:block"
          />
        </div>

        <div className="relative z-10 mx-auto grid max-w-7xl items-center gap-16 px-4 py-24 sm:px-6 lg:grid-cols-[1.05fr_0.95fr] lg:px-8 lg:py-32">
          {/* Left: message + CTAs + live stats */}
          <div>
            <h1 className="mb-6 text-5xl font-light leading-[1.05] tracking-tight sm:text-6xl lg:text-7xl">
              Kenyan law,
              <br />
              <span className="font-bold">
                answered with <span className="text-gold-400">authority</span>
              </span>
            </h1>

            <p className="mb-10 max-w-xl text-lg leading-relaxed text-brand-100/70 sm:text-xl">
              Every answer is researched against real decided cases and the
              Constitution of Kenya — with the citations to prove it. No
              guesswork, no fiction.
            </p>

            <div className="mb-14 flex animate-in flex-col gap-4 fade-in duration-700 delay-200 sm:flex-row">
              {/*
                Straight into the feature, signed in or not. The chatbot and
                search are free to try — an anonymous visitor gets a usage quota
                and only meets the sign-in wall once they exhaust it. Sending
                them to /login first asked for an account to reach something
                that never needed one, and contradicted the nav, which has
                always linked to the feature itself.
              */}
              <Button
                asChild
                className="group w-full rounded-2xl bg-gold-400 px-9 py-7 text-lg font-semibold text-brand-950 shadow-2xl shadow-brand-950/40 transition-colors duration-300 hover:scale-105 hover:bg-gold-300 sm:w-auto"
              >
                <Link to={href('/chatbot')}>
                  <MessageCircle className="mr-2 h-5 w-5 transition-transform duration-300 group-hover:scale-110" />
                  Ask Sheria Lab
                  <ArrowRight className="ml-2 h-5 w-5 transition-transform duration-300 group-hover:translate-x-1" />
                </Link>
              </Button>
              <Button
                asChild
                className="group w-full rounded-2xl border border-brand-200/20 bg-brand-50/5 px-9 py-7 text-lg text-brand-50 backdrop-blur-sm transition-colors duration-300 hover:scale-105 hover:bg-brand-50/10 sm:w-auto"
              >
                <Link to={href('/search')}>
                  <Search className="mr-2 h-5 w-5 transition-transform duration-300 group-hover:scale-110" />
                  Search case law
                </Link>
              </Button>
            </div>

            {/* Live numbers, straight from the database */}
            <dl className="grid grid-cols-2 gap-x-8 gap-y-6 sm:grid-cols-4">
              {[
                {
                  value: stats?.cases,
                  label: 'decided cases',
                },
                {
                  value: stats?.constitution_articles,
                  label: 'Constitution articles',
                },
                {
                  value: stats?.legal_domains,
                  label: 'areas of law',
                },
                {
                  value:
                    stats?.years?.from && stats?.years?.to
                      ? `${stats.years.from}–${stats.years.to}`
                      : undefined,
                  label: 'years of judgments',
                  isRange: true,
                },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="flex flex-col-reverse border-l-2 border-gold-400/50 pl-4"
                >
                  <dt className="mt-1 text-xs uppercase tracking-wider text-brand-100/70">
                    {stat.label}
                  </dt>
                  <dd className="text-2xl font-semibold tabular-nums text-brand-50 sm:text-3xl">
                    {stat.value === undefined
                      ? '—'
                      : typeof stat.value === 'number'
                        ? stat.value.toLocaleString()
                        : stat.value}
                  </dd>
                </div>
              ))}
            </dl>
          </div>

          {/* Right: a straight, evenly-spaced column of real, clickable
              cases. The pool rotates every few seconds; on each change the
              cards gently rise into place — movement upward, no wobble. */}
          <section
            aria-labelledby="hero-cases-heading"
            className="hidden min-h-[26rem] flex-col justify-center gap-4 lg:flex"
          >
            <h2 id="hero-cases-heading" className="sr-only">
              Recent judgments in the repository
            </h2>
            <div className="flex flex-col gap-4">
              {/* The hero's cases arrive from a client fetch, so before this
                  resolved the column was empty and the page jumped when three
                  cards landed in it — half of the remaining CLS. Placeholders
                  of the same height hold the space. */}
              {heroCases.length === 0 &&
                [0, 1, 2].map((key) => (
                  <div
                    key={key}
                    aria-hidden
                    className="h-[8.5rem] animate-pulse rounded-2xl border border-brand-200/10 bg-brand-900/40"
                  />
                ))}
              {heroCases.map((item, i) => (
                <Link
                  // Keying on the offset forces a remount each rotation so the
                  // rise-in animation replays as the cases change.
                  key={`${heroCardOffset}-${item.id}`}
                  to={`/cases/${item.id}`}
                  className="animate-in fade-in fill-mode-both group block rounded-2xl border border-brand-200/10 bg-brand-900/80 p-5 shadow-2xl shadow-brand-950/40 backdrop-blur transition-colors duration-300 hover:-translate-y-0.5 hover:border-gold-400/40"
                  style={{
                    animationDuration: '600ms',
                    animationDelay: `${i * 120}ms`,
                  }}
                >
                  <div className="mb-2 flex items-center gap-2 text-xs text-gold-300/90">
                    <Gavel className="h-3.5 w-3.5" />
                    <span>{getCaseCourt(item)}</span>
                    {item.year && (
                      <span className="text-brand-100/70">· {item.year}</span>
                    )}
                  </div>
                  <h3 className="mb-1 line-clamp-2 text-base font-semibold leading-snug text-brand-50">
                    {getCaseTitle(item)}
                  </h3>
                  <p className="line-clamp-2 text-sm text-brand-100/70">
                    {pickText(
                      item.summary,
                      item.summary_text,
                      item.introduction_and_background
                    ) || getCaseCitation(item)}
                  </p>
                  <span className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-gold-400 opacity-0 transition-opacity duration-300 group-hover:opacity-100">
                    Read the case
                    <ArrowRight className="h-3 w-3" />
                  </span>
                </Link>
              ))}
            </div>

            {/* Constitution chip anchoring the column */}
            <Link
              to="/constitution"
              className="inline-flex w-fit items-center gap-2 rounded-full border border-gold-400/30 bg-brand-950/90 px-4 py-2 text-sm text-gold-200 shadow-xl backdrop-blur transition-colors duration-300 hover:scale-105 hover:border-gold-400/60"
            >
              <Landmark className="h-4 w-4 text-gold-400" />
              Constitution of Kenya ·{' '}
              {stats?.constitution_articles
                ? `${stats.constitution_articles} articles`
                : 'browse articles'}
            </Link>
          </section>
        </div>

        {/* Gold hairline: hero → content */}
        <div className="relative h-px bg-gradient-to-r from-transparent via-gold-400/60 to-transparent" />
      </section>

      <section className="py-24 px-4 sm:px-6 lg:px-8 bg-white">
        <div className="max-w-7xl mx-auto space-y-12">
          <div className="text-center">
            <h2 className="text-4xl sm:text-5xl font-light text-brand-950 mb-4">
              Real Cases, Real Domains,
              <span className="font-bold block mt-2">Real Courts</span>
            </h2>
          </div>

          <div className="grid gap-8 lg:grid-cols-[1.35fr_0.65fr]">
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-medium uppercase tracking-wider text-brand-900/65">
                  Recent Cases
                </h3>
                <Link
                  to="/search"
                  className="text-sm text-brand-700 hover:text-brand-800 inline-flex items-center gap-2"
                >
                  Open search
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
              <div className="grid gap-4 md:grid-cols-2">
                {liveRecentCases.map((item) => (
                  <Link
                    key={String(item.id)}
                    to={`/cases/${item.id}`}
                    className="rounded-3xl border border-brand-800/10 bg-gradient-to-b from-white to-brand-50/70 p-5 transition-colors duration-300 hover:border-brand-500/25 hover:shadow-xl"
                  >
                    <div className="flex items-center gap-2 text-xs text-brand-900/65 mb-3">
                      <Gavel className="h-3.5 w-3.5" />
                      <span>{getCaseCourt(item)}</span>
                      {item.year && <span>{item.year}</span>}
                    </div>
                    <h3 className="text-lg font-semibold text-brand-950 leading-snug mb-2">
                      {getCaseTitle(item)}
                    </h3>
                    <p className="text-sm text-brand-900/65 mb-3">
                      {getCaseCitation(item)}
                    </p>
                    <p className="text-sm text-brand-900/75 line-clamp-3">
                      {pickText(
                        item.summary,
                        item.summary_text,
                        item.introduction_and_background,
                        item.analysis_and_determination
                      ) ||
                        'Open the search page to read the full case details.'}
                    </p>
                  </Link>
                ))}
              </div>
            </div>

            <div className="space-y-6">
              <div className="rounded-3xl border border-brand-800/10 bg-brand-950 text-white p-6">
                <p className="text-sm uppercase tracking-wider text-brand-100/70 mb-2">
                  In the repository right now
                </p>
                <p className="text-4xl font-light tabular-nums">
                  {liveTotals.totalCases.toLocaleString()}
                </p>
                <p className="text-sm text-brand-100/70 mt-2">
                  decided cases, searchable in full
                </p>
                <div className="mt-4 grid grid-cols-2 gap-3 border-t border-brand-200/10 pt-4 text-sm">
                  <div>
                    <p className="text-xl font-semibold tabular-nums text-gold-300">
                      {stats?.constitution_articles?.toLocaleString() ?? '—'}
                    </p>
                    <p className="text-xs text-brand-100/70">
                      Constitution articles
                    </p>
                  </div>
                  <div>
                    <p className="text-xl font-semibold tabular-nums text-gold-300">
                      {stats?.legal_domains?.toLocaleString() ?? '—'}
                    </p>
                    <p className="text-xs text-brand-100/70">areas of law</p>
                  </div>
                </div>
              </div>

              <div className="rounded-3xl border border-brand-800/10 p-6">
                <h3 className="text-sm font-medium uppercase tracking-wider text-brand-900/65 mb-4">
                  Top Legal Domains
                </h3>
                <div className="flex flex-wrap gap-2">
                  {liveLegalDomains.map((domain) => (
                    <Link key={domain.value} to="/search">
                      <Badge className="bg-brand-500/10 text-brand-900 border border-brand-700/10 px-3 py-2 hover:bg-brand-500/15">
                        {domain.value} ({domain.count.toLocaleString()})
                      </Badge>
                    </Link>
                  ))}
                </div>
              </div>

              <div className="rounded-3xl border border-brand-800/10 p-6">
                <h3 className="text-sm font-medium uppercase tracking-wider text-brand-900/65 mb-4">
                  Active Courts
                </h3>
                <div className="space-y-3">
                  {liveCourts.map((court) => (
                    <div
                      key={court.value}
                      className="flex items-center justify-between text-sm"
                    >
                      <span className="text-brand-950/85">{court.value}</span>
                      <span className="text-brand-900/65">
                        {court.count.toLocaleString()}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Constitution showcase — live articles from the database */}
      <section className="relative overflow-hidden bg-brand-950 py-24 px-4 sm:px-6 lg:px-8">
        <div className="absolute inset-0" aria-hidden>
          <div className="absolute top-[-30%] left-1/2 h-[24rem] w-[40rem] -translate-x-1/2 rounded-full bg-gold-400/8 blur-3xl" />
        </div>
        <div className="relative mx-auto max-w-7xl">
          <div className="mb-14 flex flex-col items-start justify-between gap-6 md:flex-row md:items-end">
            <div>
              <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-gold-400/25 bg-gold-400/10 px-4 py-1.5">
                <Landmark className="h-4 w-4 text-gold-300" />
                <span className="text-xs font-medium uppercase tracking-wider text-gold-200">
                  The supreme law
                </span>
              </div>
              <h2 className="text-4xl font-light text-brand-50 sm:text-5xl">
                The Constitution of Kenya,
                <span className="mt-2 block font-bold">article by article</span>
              </h2>
            </div>
            <Button
              asChild
              className="group rounded-2xl bg-gold-400 px-8 py-6 font-semibold text-brand-950 transition-colors duration-300 hover:scale-105 hover:bg-gold-300"
            >
              <Link to="/constitution">
                Browse{' '}
                {stats?.constitution_articles
                  ? `all ${stats.constitution_articles} articles`
                  : 'the articles'}
                <ArrowRight className="ml-2 h-4 w-4 transition-transform duration-300 group-hover:translate-x-1" />
              </Link>
            </Button>
          </div>

          <div className="grid gap-6 md:grid-cols-3">
            {(constitutionPreview?.results ?? []).map((article) => (
              <Link
                key={article.id}
                to="/constitution"
                className="group rounded-3xl border border-brand-200/10 bg-brand-900/60 p-6 backdrop-blur transition-colors duration-300 hover:border-gold-400/40 hover:shadow-2xl hover:shadow-brand-950/50"
              >
                <div className="mb-3 flex items-baseline gap-3">
                  <span className="text-3xl font-black text-gold-400/90">
                    {article.article_number}
                  </span>
                  <span className="text-xs uppercase tracking-wider text-brand-100/70">
                    {article.chapter}
                  </span>
                </div>
                <h3 className="mb-2 text-lg font-semibold text-brand-50">
                  {article.title}
                </h3>
                <p className="line-clamp-4 text-sm leading-relaxed text-brand-100/70">
                  {article.text}
                </p>
                <span className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-gold-400 opacity-0 transition-opacity duration-300 group-hover:opacity-100">
                  Read in full
                  <ArrowRight className="h-3 w-3" />
                </span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* How it works — editorial, mirrors the real pipeline */}
      <section
        id="how-it-works"
        className="bg-white px-4 py-28 sm:px-6 lg:px-8"
      >
        {/* The intro column was capped at `max-w-md` inside a 0.85fr track, so
            roughly 300px of it was never used at 1440px (H3). The cap is gone
            and the columns are closer to even. */}
        <div className="mx-auto grid max-w-7xl gap-12 lg:grid-cols-[0.95fr_1.05fr]">
          <div className="lg:sticky lg:top-32 lg:self-start">
            <p className="mb-4 text-xs font-semibold uppercase tracking-[0.2em] text-gold-700">
              How Sheria Lab works
            </p>
            <h2 className="mb-6 text-4xl font-light leading-tight text-brand-950 sm:text-5xl">
              Built the way a
              <span className="block font-bold">lawyer works</span>
            </h2>
            <p className="leading-relaxed text-brand-900/65">
              Sheria Lab is not a search box with manners. Each question is
              researched, reasoned through, and reviewed before you see a word —
              the same discipline you would expect of counsel.
            </p>
          </div>

          <ol className="divide-y divide-brand-800/10">
            {[
              {
                step: '01',
                title: 'Research',
                desc: `Your question is searched across ${
                  liveTotals.totalCases
                    ? liveTotals.totalCases.toLocaleString()
                    : 'thousands of'
                } decided cases and the full Constitution — the AI plans its own lookups, refining until it finds the authorities that fit.`,
              },
              {
                step: '02',
                title: 'Reason',
                desc: 'It argues from what it found: the governing Articles, the closest precedents with their real outcomes, and how they apply to your situation — never from memory alone.',
              },
              {
                step: '03',
                title: 'Verify',
                desc: 'Before anything reaches you, a reviewer pass checks that every part of your question was answered and every citation is supported by the source. Unverified claims do not ship.',
              },
            ].map((item) => (
              <li key={item.step} className="group flex gap-8 py-10 first:pt-0">
                {/* `brand-100` was a 1.14:1 watermark — invisible to anyone
                    with low vision, and axe flags it whether or not it is
                    aria-hidden. `brand-400` is 3.23:1, which clears the
                    large-text threshold at 48px while staying a background
                    numeral. Still hidden from assistive tech: the sequence is
                    carried by the list order and the heading beside it. */}
                <span
                  aria-hidden
                  className="text-5xl font-black tabular-nums text-brand-400 transition-colors duration-300 group-hover:text-gold-400"
                >
                  {item.step}
                </span>
                <div>
                  <h3 className="mb-2 text-2xl font-bold text-brand-950">
                    {item.title}
                  </h3>
                  <p className="max-w-xl leading-relaxed text-brand-900/65">
                    {item.desc}
                  </p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/*
        The marketplace, for both sides of it. Until this section existed the
        only route to a human advocate was the nav item — a visitor who came to
        the landing page for "I need a lawyer" had nothing to click, and an
        advocate had no way to learn they could list themselves at all.

        Hidden until the feature ships: this is the landing page's loudest
        invitation into it, so it cannot stay while the nav entry is gone.
      */}
      {marketplace && (
        <section className="border-y border-brand-800/10 bg-brand-50/50 px-4 py-28 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-7xl">
            {/* Heading and standfirst sat stacked in a `max-w-2xl` block, which
                left the entire right half of the section empty above the two
                cards (H3). Side by side at `lg`, stacked below it. */}
            <div className="grid gap-x-12 gap-y-6 lg:grid-cols-2 lg:items-end">
              <div>
                <p className="mb-4 text-xs font-semibold uppercase tracking-[0.2em] text-gold-700">
                  Talk to a human
                </p>
                <h2 className="text-4xl font-light leading-tight text-brand-950 sm:text-5xl">
                  When research is not enough,
                  <span className="block font-bold">find an advocate</span>
                </h2>
              </div>
              <p className="leading-relaxed text-brand-900/65">
                Sheria Lab answers the question. Some matters need someone who
                can act on it. Browse verified advocates and law firms across
                Kenya, filter by practice area and county, and send a request —
                free, and with no obligation on either side.
              </p>
            </div>

            <div className="mt-14 grid gap-6 lg:grid-cols-2">
              {/* Client side */}
              <div className="flex h-full flex-col rounded-2xl border border-brand-800/10 bg-white p-8 shadow-sm">
                <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-brand-800/8">
                  <Scale className="h-5 w-5 text-brand-800" aria-hidden />
                </span>
                <h3 className="mt-5 text-2xl font-bold text-brand-950">
                  I need legal help
                </h3>
                <p className="mt-3 flex-1 leading-relaxed text-brand-900/65">
                  Describe your matter once. Send it to the advocates or firms
                  you choose, track every reply in one place, and message the
                  ones who accept.
                </p>
                <div className="mt-7 flex flex-wrap gap-3">
                  <Button asChild size="lg">
                    <Link to="/find-legal-help">
                      Find a lawyer
                      <ArrowRight className="ml-2 h-4 w-4" />
                    </Link>
                  </Button>
                  <Button asChild size="lg" variant="outline">
                    <Link to="/lawyers">Browse advocates</Link>
                  </Button>
                </div>
              </div>

              {/* Professional side */}
              <div className="flex h-full flex-col rounded-2xl border border-brand-800/10 bg-brand-950 p-8 shadow-sm">
                <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-gold-400/15">
                  <Building2 className="h-5 w-5 text-gold-300" aria-hidden />
                </span>
                <h3 className="mt-5 text-2xl font-bold text-brand-50">
                  I am an advocate or a firm
                </h3>
                <p className="mt-3 flex-1 leading-relaxed text-brand-100/70">
                  List your practice, set the areas you take on, and receive
                  client requests directly. Listing is free, and so is receiving
                  requests.
                </p>
                <div className="mt-7 flex flex-wrap gap-3">
                  <Button
                    asChild
                    size="lg"
                    className="bg-gold-400 text-brand-950 hover:bg-gold-300"
                  >
                    {/*
                    Always the chooser, signed in or not: it explains the two
                    paths, and the wizard behind it prompts for sign-in with a
                    returnTo, so an anonymous visitor lands back where they were.
                  */}
                    <Link to="/join-marketplace">
                      Join the marketplace
                      <ArrowRight className="ml-2 h-4 w-4" />
                    </Link>
                  </Button>
                  <Button
                    asChild
                    size="lg"
                    variant="ghost"
                    className="border border-brand-200/20 text-brand-50 hover:bg-brand-400/10 hover:text-brand-50"
                  >
                    <Link to="/firms">Browse firms</Link>
                  </Button>
                </div>
                <p className="mt-5 flex items-center gap-2 text-sm text-brand-100/70">
                  <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden />
                  Every profile is verified by our team before it goes live.
                </p>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Premium CTA Section */}
      <section className="py-32 px-4 sm:px-6 lg:px-8 bg-gradient-to-b from-brand-50/70 to-white">
        <div className="max-w-5xl mx-auto">
          <div className="relative bg-brand-950 rounded-4xl overflow-hidden">
            {/* Background Pattern */}
            <div className="absolute inset-0 opacity-10">
              <div className="absolute top-0 left-0 w-full h-full bg-gradient-to-br from-white via-transparent to-transparent" />
              {decorativeRings.map((ring) => (
                <div
                  key={`${ring.left}-${ring.top}`}
                  className="absolute h-32 w-32 rounded-full border border-white/20"
                  style={{ left: `${ring.left}%`, top: `${ring.top}%` }}
                />
              ))}
            </div>

            <div className="relative text-center py-24 px-8">
              <h2 className="text-5xl sm:text-6xl font-light text-white mb-6">
                Ready to Transform Your
                <span className="font-bold block mt-2">Legal Research?</span>
              </h2>
              <p className="text-xl text-white/75 mb-12 max-w-2xl mx-auto">
                Open the research workspace and continue with search or the AI
                assistant.
              </p>
              <Button
                asChild
                className="bg-gold-400 text-brand-950 hover:bg-gold-300 text-lg px-12 py-8 rounded-2xl shadow-2xl transition-colors duration-300 hover:scale-105 group"
              >
                <Link to={href('/chatbot')}>
                  {isAuthenticated ? 'Open Workspace' : 'Get Started'}
                  <ArrowRight className="h-5 w-5 ml-2 transition-transform duration-300 group-hover:translate-x-1" />
                </Link>
              </Button>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
