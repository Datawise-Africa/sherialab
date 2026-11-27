/**
 * A lawyer's public profile (spec §38).
 *
 * Public, but narrower than the owner's own view: an individual advocate's
 * phone number and street address are personal data and are not published
 * (spec §95). Contact goes through the platform's request flow instead — the
 * button below is where sign-in is prompted, per spec §8.
 */

import { useState } from 'react';
import { Link, useParams } from 'react-router';
import {
  ArrowLeft,
  Briefcase,
  Building2,
  GraduationCap,
  Languages,
  MapPin,
  Video,
} from 'lucide-react';
import { Badge } from '~/components/ui/badge';
import { Card, CardContent } from '~/components/ui/card';
import {
  useLawyerProfileQuery,
  useMyLawyerProfileQuery,
  useProfileReviewsQuery,
} from '~/features/marketplace';
import { useAuthStore } from '~/features/auth';
import { generateSEOTags } from '~/lib/utils/seo';
import { getInitials } from '~/lib/utils/text';

import { ContactButton } from './_components/contact-dialog';
import { Rating, VerifiedBadge } from './_components/rating';
import { ReviewList } from './_components/review-list';
import {
  ProfileNotFound,
  ProfileSkeleton,
  Section,
} from './_components/profile-shell';

export function meta() {
  return generateSEOTags({
    title: 'Advocate Profile',
    description:
      'View an advocate’s practice areas, experience, languages and client reviews on Sheria Lab.',
  });
}

const formatYear = (value?: string | null) =>
  value ? new Date(value).getFullYear() : null;

export default function LawyerProfilePage() {
  const { id } = useParams();
  const profileQuery = useLawyerProfileQuery(id);
  const [reviewPage, setReviewPage] = useState(1);
  const reviewsQuery = useProfileReviewsQuery('lawyer', id, reviewPage);

  // Only the advocate these reviews are about may report one. A plain client
  // 404s on `lawyers/me/`, which the hook reads as "not a professional".
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const myProfileQuery = useMyLawyerProfileQuery(isAuthenticated);
  const isOwnProfile = Boolean(id && myProfileQuery.data?.id === id);

  if (profileQuery.isLoading) return <ProfileSkeleton />;
  if (profileQuery.isError || !profileQuery.data) {
    return (
      <ProfileNotFound
        title="Advocate not found"
        description="This profile is not available. It may have been removed, or the link may be out of date."
      />
    );
  }

  const lawyer = profileQuery.data;
  const reviews = reviewsQuery.data?.results ?? [];
  const reviewTotal = reviewsQuery.data?.count ?? lawyer.review_count;

  return (
    <div className="min-h-screen bg-brand-50/40">
      {/* ── Header ─────────────────────────────────────────────────────── */}
      <header className="border-b border-brand-800/10 bg-brand-950">
        <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
          <Link
            to="/find-legal-help"
            className="inline-flex items-center gap-1.5 text-sm text-brand-100/70 transition-colors duration-200 hover:text-brand-50"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
            Back to search
          </Link>

          <div className="mt-6 flex flex-col gap-5 sm:flex-row sm:items-start">
            {lawyer.profile_photo ? (
              <img
                src={lawyer.profile_photo}
                alt=""
                className="h-24 w-24 rounded-full object-cover ring-2 ring-gold-400/25 sm:h-28 sm:w-28"
              />
            ) : (
              <div className="flex h-24 w-24 items-center justify-center rounded-full bg-brand-400/10 text-2xl font-medium tracking-wide text-brand-50 ring-2 ring-gold-400/20 sm:h-28 sm:w-28 sm:text-3xl">
                {getInitials(lawyer.name)}
              </div>
            )}

            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-3">
                <h1 className="text-2xl font-light tracking-tight text-brand-50 sm:text-3xl">
                  {lawyer.name}
                </h1>
                {lawyer.is_verified && <VerifiedBadge />}
              </div>

              {lawyer.professional_title && (
                <p className="mt-1 text-brand-100/70">
                  {lawyer.professional_title}
                </p>
              )}

              {/*
                The headline sits below the formal title and carries more
                weight than it: the title is a credential every advocate here
                shares, the headline is the part that is theirs.
              */}
              {lawyer.tagline && (
                <p className="mt-2 max-w-2xl text-base leading-relaxed text-brand-50/90 sm:text-lg">
                  {lawyer.tagline}
                </p>
              )}

              <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-brand-100/70">
                {lawyer.location && (
                  <span className="flex items-center gap-1.5">
                    <MapPin className="h-3.5 w-3.5" aria-hidden />
                    {lawyer.location}
                  </span>
                )}
                {lawyer.years_of_experience > 0 && (
                  <span className="flex items-center gap-1.5">
                    <Briefcase className="h-3.5 w-3.5" aria-hidden />
                    {lawyer.years_of_experience}{' '}
                    {lawyer.years_of_experience === 1 ? 'year' : 'years'} of
                    practice
                  </span>
                )}
                {lawyer.remote_consultation_available && (
                  <span className="flex items-center gap-1.5 text-gold-300/80">
                    <Video className="h-3.5 w-3.5" aria-hidden />
                    Remote consultations
                  </span>
                )}
              </div>

              <div className="mt-4">
                <Rating
                  rating={lawyer.average_rating}
                  reviewCount={lawyer.review_count}
                  size="md"
                  className="[&_span]:text-brand-50 [&_span:last-child]:text-brand-100/70"
                />
              </div>
            </div>

            {/* Contact — the point where signing in is asked for (spec §8). */}
            <div className="shrink-0">
              <ContactButton
                target={{ id: lawyer.id, type: 'lawyer', name: lawyer.name }}
                className="w-full border-0 bg-gold-400 text-brand-950 shadow-lg shadow-brand-950/20 transition-all duration-300 hover:bg-gold-300 sm:w-auto"
              />
            </div>
          </div>
        </div>
      </header>

      {/* ── Body ───────────────────────────────────────────────────────── */}
      <div className="mx-auto max-w-5xl px-4 py-8 pb-24 sm:px-6 lg:px-8 lg:pb-8">
        <div className="grid gap-8 lg:grid-cols-3">
          <div className="space-y-8 lg:col-span-2">
            {lawyer.biography && (
              <Section title="About">
                <p className="text-sm leading-relaxed whitespace-pre-wrap text-brand-900/80">
                  {lawyer.biography}
                </p>
              </Section>
            )}

            {lawyer.experiences.length > 0 && (
              <Section title="Experience" icon={Briefcase}>
                <ol className="space-y-5">
                  {lawyer.experiences.map((entry) => (
                    <li
                      key={`${entry.organization}-${entry.start_date}`}
                      className="border-l-2 border-brand-500/20 pl-4"
                    >
                      <p className="font-medium text-brand-950">
                        {entry.position}
                      </p>
                      <p className="text-sm text-brand-900/65">
                        {entry.organization}
                      </p>
                      <p className="mt-0.5 text-xs text-brand-900/65">
                        {formatYear(entry.start_date)} —{' '}
                        {entry.is_current
                          ? 'Present'
                          : (formatYear(entry.end_date) ?? '')}
                      </p>
                      {entry.description && (
                        <p className="mt-2 text-sm leading-relaxed text-brand-900/70">
                          {entry.description}
                        </p>
                      )}
                    </li>
                  ))}
                </ol>
              </Section>
            )}

            {lawyer.education.length > 0 && (
              <Section title="Education" icon={GraduationCap}>
                <ol className="space-y-4">
                  {lawyer.education.map((entry) => (
                    <li
                      key={`${entry.institution}-${entry.qualification}`}
                      className="border-l-2 border-brand-500/20 pl-4"
                    >
                      <p className="font-medium text-brand-950">
                        {entry.qualification}
                        {entry.field_of_study && (
                          <span className="font-normal text-brand-900/65">
                            {' '}
                            · {entry.field_of_study}
                          </span>
                        )}
                      </p>
                      <p className="text-sm text-brand-900/65">
                        {entry.institution}
                      </p>
                      {(entry.start_year || entry.end_year) && (
                        <p className="mt-0.5 text-xs text-brand-900/65">
                          {entry.start_year} — {entry.end_year ?? 'Present'}
                        </p>
                      )}
                    </li>
                  ))}
                </ol>
              </Section>
            )}

            <Section title={`Reviews${reviewTotal ? ` (${reviewTotal})` : ''}`}>
              <ReviewList
                reviews={reviews}
                isLoading={reviewsQuery.isLoading}
                canReport={isOwnProfile}
                total={reviewTotal}
                hasMore={Boolean(reviewsQuery.data?.next)}
                isFetchingMore={reviewsQuery.isFetching}
                onLoadMore={() => setReviewPage((page) => page + 1)}
              />
            </Section>
          </div>

          {/* ── Sidebar ──────────────────────────────────────────────── */}
          {/* Sticky from here down: the one action on the page scrolled out of
              reach the moment the reader got into Experience or Reviews, which
              is exactly when they decide to make contact (PS16). */}
          <aside className="space-y-5 lg:sticky lg:top-6 lg:self-start">
            <Card className="hidden border border-brand-800/10 lg:block">
              <CardContent className="p-5">
                <ContactButton
                  target={{ id: lawyer.id, type: 'lawyer', name: lawyer.name }}
                  caption={false}
                  className="w-full"
                />
                <p className="mt-2 text-center text-xs text-brand-900/65">
                  Replies come to your Sheria Lab inbox.
                </p>
              </CardContent>
            </Card>
            <Card className="border border-brand-800/10">
              <CardContent className="space-y-5 p-5">
                <div>
                  <h3 className="text-xs font-medium tracking-wider text-brand-900/65 uppercase">
                    Practice areas
                  </h3>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {lawyer.practice_areas.map((area) => (
                      <Badge
                        key={area.slug}
                        variant="secondary"
                        className="border border-brand-700/15 bg-brand-500/10 font-normal text-brand-900/75"
                      >
                        {area.name}
                      </Badge>
                    ))}
                  </div>
                </div>

                {lawyer.specializations.length > 0 && (
                  <div>
                    <h3 className="text-xs font-medium tracking-wider text-brand-900/65 uppercase">
                      Specializations
                    </h3>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {lawyer.specializations.map((item) => (
                        <Badge
                          key={item.slug}
                          variant="secondary"
                          className="border border-sky-700/15 bg-sky-500/10 font-normal text-sky-900/80"
                        >
                          {item.name}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}

                {lawyer.languages.length > 0 && (
                  <div>
                    <h3 className="flex items-center gap-1.5 text-xs font-medium tracking-wider text-brand-900/65 uppercase">
                      <Languages className="h-3 w-3" aria-hidden />
                      Languages
                    </h3>
                    <p className="mt-2 text-sm text-brand-900/75">
                      {lawyer.languages.map((item) => item.name).join(', ')}
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>

            {lawyer.firms.length > 0 && (
              <Card className="border border-brand-800/10">
                <CardContent className="p-5">
                  <h3 className="flex items-center gap-1.5 text-xs font-medium tracking-wider text-brand-900/65 uppercase">
                    <Building2 className="h-3 w-3" aria-hidden />
                    Firms
                  </h3>
                  <ul className="mt-3 space-y-2">
                    {lawyer.firms.map((firm) => (
                      <li key={firm.id}>
                        <Link
                          to={`/firms/${firm.id}`}
                          className="text-sm text-brand-800 underline-offset-4 transition-colors duration-200 hover:text-brand-700 hover:underline"
                        >
                          {firm.name}
                        </Link>
                        <p className="text-xs text-brand-900/65">{firm.role}</p>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            )}
          </aside>
        </div>
      </div>

      {/* On a phone the sidebar sits below every section, so the sticky card
          above cannot help — the action rides the bottom edge instead. */}
      <div className="fixed inset-x-0 bottom-0 z-40 border-t border-brand-900/10 bg-white/95 p-3 backdrop-blur-sm lg:hidden">
        <ContactButton
          target={{ id: lawyer.id, type: 'lawyer', name: lawyer.name }}
          caption={false}
          className="w-full"
        />
      </div>
    </div>
  );
}
