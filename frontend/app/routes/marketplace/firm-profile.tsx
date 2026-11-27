/**
 * A law firm's public profile (spec §39).
 *
 * Wider than a lawyer's on purpose: a firm's email, phone, website and office
 * addresses *are* published, where an individual advocate's are not. A firm is
 * a business advertising for instruction and its address is already public
 * information; an advocate's mobile number is personal data (spec §95).
 *
 * Team members are names and roles only — never emails — and a member links
 * through to their own profile only when that profile is itself public.
 */

import { useState } from 'react';
import { Link, useParams } from 'react-router';
import {
  ArrowLeft,
  Building2,
  Globe,
  Languages,
  Mail,
  MapPin,
  Phone,
  Users,
} from 'lucide-react';
import { Badge } from '~/components/ui/badge';
import { Card, CardContent } from '~/components/ui/card';
import {
  useFirmProfileQuery,
  useMyFirmsQuery,
  useProfileReviewsQuery,
} from '~/features/marketplace';
import { useAuthStore } from '~/features/auth';
import { generateSEOTags } from '~/lib/utils/seo';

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
    title: 'Law Firm Profile',
    description:
      'View a law firm’s practice areas, offices, team and client reviews on Sheria Lab.',
  });
}

/** Only render links we would follow ourselves — never a raw `javascript:` href. */
const safeWebsite = (url?: string) => {
  if (!url) return null;
  try {
    const parsed = new URL(url.startsWith('http') ? url : `https://${url}`);
    return ['http:', 'https:'].includes(parsed.protocol) ? parsed.href : null;
  } catch {
    return null;
  }
};

export default function FirmProfilePage() {
  const { id } = useParams();
  const profileQuery = useFirmProfileQuery(id);
  const [reviewPage, setReviewPage] = useState(1);
  const reviewsQuery = useProfileReviewsQuery('firm', id, reviewPage);

  // Reporting a review about the firm is a firm-administrator action — an
  // ordinary member of the same firm does not get the control (spec §84).
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const myFirmsQuery = useMyFirmsQuery(isAuthenticated);
  const isFirmAdmin = Boolean(
    id &&
    myFirmsQuery.data?.some(
      (entry) => entry.firm.id === id && entry.is_firm_admin
    )
  );

  if (profileQuery.isLoading) return <ProfileSkeleton />;
  if (profileQuery.isError || !profileQuery.data) {
    return (
      <ProfileNotFound
        title="Firm not found"
        description="This profile is not available. It may have been removed, or the link may be out of date."
      />
    );
  }

  const firm = profileQuery.data;
  const website = safeWebsite(firm.website);
  const reviews = reviewsQuery.data?.results ?? [];
  const reviewTotal = reviewsQuery.data?.count ?? firm.review_count;

  return (
    <div className="min-h-screen bg-brand-50/40">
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
            {firm.logo ? (
              <img
                src={firm.logo}
                alt=""
                className="h-24 w-24 rounded-xl bg-white object-contain p-2 ring-2 ring-gold-400/25 sm:h-28 sm:w-28"
              />
            ) : (
              <div className="flex h-24 w-24 items-center justify-center rounded-xl bg-brand-400/10 ring-2 ring-gold-400/20 sm:h-28 sm:w-28">
                <Building2
                  className="h-10 w-10 text-brand-100/70"
                  aria-hidden
                />
              </div>
            )}

            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-3">
                <h1 className="text-2xl font-light tracking-tight text-brand-50 sm:text-3xl">
                  {firm.name}
                </h1>
                {firm.is_verified && <VerifiedBadge />}
              </div>

              {/* The firm's own line, above the facts anyone could look up. */}
              {firm.tagline && (
                <p className="mt-2 max-w-2xl text-base leading-relaxed text-brand-50/90 sm:text-lg">
                  {firm.tagline}
                </p>
              )}

              <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-brand-100/70">
                {firm.location && (
                  <span className="flex items-center gap-1.5">
                    <MapPin className="h-3.5 w-3.5" aria-hidden />
                    {firm.location}
                  </span>
                )}
                {/* `number_of_advocates` is typed into a free-text field by
                    the firm. Rendering it plainly beside a Verified badge made
                    a marketing claim look checked, while the roster below said
                    something else (Y3). The verified members are the number we
                    actually know; the firm's own figure is attributed to it. */}
                {firm.team.length > 0 ? (
                  <span className="flex items-center gap-1.5">
                    <Users className="h-3.5 w-3.5" aria-hidden />
                    {firm.team.length} listed{' '}
                    {firm.team.length === 1 ? 'advocate' : 'advocates'}
                  </span>
                ) : (
                  firm.number_of_advocates > 0 && (
                    <span
                      className="flex items-center gap-1.5"
                      title="Stated by the firm. Sheria Lab has not verified this figure."
                    >
                      <Users className="h-3.5 w-3.5" aria-hidden />
                      Firm states {firm.number_of_advocates} advocates
                    </span>
                  )
                )}
                {firm.year_established && (
                  <span className="flex items-center gap-1.5">
                    <span
                      className="h-1 w-1 rounded-full bg-brand-100/30"
                      aria-hidden
                    />
                    Established {firm.year_established}
                  </span>
                )}
              </div>

              <div className="mt-4">
                <Rating
                  rating={firm.average_rating}
                  reviewCount={firm.review_count}
                  size="md"
                  className="[&_span]:text-brand-50 [&_span:last-child]:text-brand-100/70"
                />
              </div>
            </div>

            <div className="shrink-0">
              <ContactButton
                target={{ id: firm.id, type: 'firm', name: firm.name }}
                className="w-full border-0 bg-gold-400 text-brand-950 shadow-lg shadow-brand-950/20 transition-all duration-300 hover:bg-gold-300 sm:w-auto"
              />
            </div>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="grid gap-8 lg:grid-cols-3">
          <div className="space-y-8 lg:col-span-2">
            {(firm.about || firm.biography) && (
              <Section title="About the firm">
                <p className="text-sm leading-relaxed whitespace-pre-wrap text-brand-900/80">
                  {firm.about || firm.biography}
                </p>
              </Section>
            )}

            {firm.team.length > 0 && (
              <Section title="Team" icon={Users}>
                <div className="grid gap-3 sm:grid-cols-2">
                  {firm.team.map((member) => (
                    <Card
                      key={`${member.name}-${member.role}`}
                      className="border border-brand-800/10"
                    >
                      <CardContent className="p-4">
                        {member.profile_id ? (
                          <Link
                            to={`/lawyers/${member.profile_id}`}
                            className="text-sm font-medium text-brand-800 underline-offset-4 transition-colors duration-200 hover:text-brand-700 hover:underline"
                          >
                            {member.name}
                          </Link>
                        ) : (
                          <p className="text-sm font-medium text-brand-950">
                            {member.name}
                          </p>
                        )}
                        <p className="mt-0.5 text-xs text-brand-900/65">
                          {member.title || member.role}
                        </p>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </Section>
            )}

            {firm.offices.length > 0 && (
              <Section title="Offices" icon={MapPin}>
                <div className="space-y-3">
                  {firm.offices.map((office, index) => (
                    <Card
                      key={`${office.label}-${index}`}
                      className="border border-brand-800/10"
                    >
                      <CardContent className="p-4">
                        <div className="flex items-center gap-2">
                          <p className="text-sm font-medium text-brand-950">
                            {office.label || 'Office'}
                          </p>
                          {office.is_primary && (
                            <Badge
                              variant="secondary"
                              className="border border-brand-700/15 bg-brand-500/10 text-[11px] font-normal text-brand-800"
                            >
                              Main
                            </Badge>
                          )}
                        </div>
                        <p className="mt-1 text-sm text-brand-900/70">
                          {[
                            office.building,
                            office.physical_address,
                            office.office_area,
                            office.city,
                            office.county,
                          ]
                            .filter(Boolean)
                            .join(', ')}
                        </p>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </Section>
            )}

            <Section title={`Reviews${reviewTotal ? ` (${reviewTotal})` : ''}`}>
              <ReviewList
                reviews={reviews}
                isLoading={reviewsQuery.isLoading}
                canReport={isFirmAdmin}
                total={reviewTotal}
                hasMore={Boolean(reviewsQuery.data?.next)}
                isFetchingMore={reviewsQuery.isFetching}
                onLoadMore={() => setReviewPage((page) => page + 1)}
              />
            </Section>
          </div>

          <aside className="space-y-5">
            <Card className="border border-brand-800/10">
              <CardContent className="space-y-5 p-5">
                <div>
                  <h3 className="text-xs font-medium tracking-wider text-brand-900/65 uppercase">
                    Practice areas
                  </h3>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {firm.practice_areas.map((area) => (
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

                {firm.languages.length > 0 && (
                  <div>
                    <h3 className="flex items-center gap-1.5 text-xs font-medium tracking-wider text-brand-900/65 uppercase">
                      <Languages className="h-3 w-3" aria-hidden />
                      Languages
                    </h3>
                    <p className="mt-2 text-sm text-brand-900/75">
                      {firm.languages.map((item) => item.name).join(', ')}
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>

            {(firm.email || firm.phone_number || website) && (
              <Card className="border border-brand-800/10">
                <CardContent className="space-y-3 p-5">
                  <h3 className="text-xs font-medium tracking-wider text-brand-900/65 uppercase">
                    Contact details
                  </h3>
                  {firm.email && (
                    <a
                      href={`mailto:${firm.email}`}
                      className="flex items-center gap-2 text-sm text-brand-800 transition-colors duration-200 hover:text-brand-700"
                    >
                      <Mail className="h-3.5 w-3.5 shrink-0" aria-hidden />
                      <span className="break-all">{firm.email}</span>
                    </a>
                  )}
                  {firm.phone_number && (
                    <a
                      href={`tel:${firm.phone_number}`}
                      className="flex items-center gap-2 text-sm text-brand-800 transition-colors duration-200 hover:text-brand-700"
                    >
                      <Phone className="h-3.5 w-3.5 shrink-0" aria-hidden />
                      {firm.phone_number}
                    </a>
                  )}
                  {website && (
                    <a
                      href={website}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="flex items-center gap-2 text-sm text-brand-800 transition-colors duration-200 hover:text-brand-700"
                    >
                      <Globe className="h-3.5 w-3.5 shrink-0" aria-hidden />
                      <span className="break-all">{website}</span>
                    </a>
                  )}
                  <p className="pt-1 text-xs text-brand-900/65">
                    Contacting through Sheria Lab keeps a record of your request
                    and lets you review the firm afterwards.
                  </p>
                </CardContent>
              </Card>
            )}
          </aside>
        </div>
      </div>
    </div>
  );
}
