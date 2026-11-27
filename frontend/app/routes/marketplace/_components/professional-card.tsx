/**
 * A search result — one lawyer or one firm (spec §36).
 *
 * A single component renders both kinds, because a combined search returns them
 * interleaved in one list and they must sit on the same visual footing. The
 * `type` discriminator on every row picks the few fields that genuinely differ:
 * years of practice versus firm size, photo versus logo.
 */

import { Link } from 'react-router';
import { Building2, MapPin, Video } from 'lucide-react';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { cn } from '~/lib/utils';
import { getInitials } from '~/lib/utils/text';
import type { ProfessionalCard } from '~/lib/types/marketplace';

import { ContactButton } from './contact-dialog';
import { Rating, VerifiedBadge } from './rating';

/** Practice areas shown before collapsing into "+N more". */
const VISIBLE_AREAS = 3;

interface ProfessionalCardProps {
  item: ProfessionalCard;
  index?: number;
}

export function ProfessionalResultCard({
  item,
  index = 0,
}: Readonly<ProfessionalCardProps>) {
  const isLawyer = item.type === 'lawyer';
  const href = isLawyer ? `/lawyers/${item.id}` : `/firms/${item.id}`;
  const image = isLawyer ? item.profile_photo : item.logo;
  const areas = item.practice_areas.slice(0, VISIBLE_AREAS);
  const hiddenAreaCount = item.practice_areas.length - areas.length;

  return (
    <Card
      className="group animate-in fade-in slide-in-from-bottom-2 border border-brand-800/10 transition-all duration-300 hover:border-brand-500/25 hover:shadow-lg"
      style={{ animationDelay: `${Math.min(index, 10) * 50}ms` }}
    >
      <CardContent className="p-5 sm:p-6">
        <div className="flex gap-4">
          {/* Avatar / logo */}
          <div className="shrink-0">
            {image ? (
              <img
                src={image}
                alt=""
                className={cn(
                  'h-16 w-16 object-cover ring-1 ring-brand-800/10 sm:h-20 sm:w-20',
                  isLawyer ? 'rounded-full' : 'rounded-xl bg-white p-1'
                )}
              />
            ) : (
              <div
                className={cn(
                  'flex h-16 w-16 items-center justify-center bg-brand-500/10 text-brand-700 ring-1 ring-brand-800/10 sm:h-20 sm:w-20',
                  isLawyer ? 'rounded-full' : 'rounded-xl'
                )}
              >
                {isLawyer ? (
                  // Initials rather than a person glyph: five photoless
                  // advocates were five identical grey circles (PS10).
                  <span className="text-lg font-medium tracking-wide sm:text-xl">
                    {getInitials(item.name)}
                  </span>
                ) : (
                  <Building2 className="h-7 w-7" aria-hidden />
                )}
              </div>
            )}
          </div>

          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Link
                    to={href}
                    className="text-lg font-light text-brand-950 underline-offset-4 transition-colors duration-200 hover:text-brand-700 hover:underline sm:text-xl"
                  >
                    {item.name}
                  </Link>
                  {item.is_verified && <VerifiedBadge size="sm" />}
                </div>

                <p className="mt-0.5 text-sm text-brand-900/65">
                  {/* "12 advocates" is the firm's own figure, and the card
                      carries a Verified badge — so it is attributed rather
                      than stated as fact (Y3). */}
                  {isLawyer
                    ? item.professional_title || 'Advocate'
                    : `Law firm${
                        item.number_of_advocates
                          ? ` · states ${item.number_of_advocates} advocates`
                          : ''
                      }`}
                </p>

                {/*
                  Two lines at most: in a list of results the headline is the
                  only thing distinguishing advocates who share a title and a
                  practice area.
                */}
                {item.tagline && (
                  <p className="mt-1.5 line-clamp-2 text-sm leading-relaxed text-brand-900/75">
                    {item.tagline}
                  </p>
                )}
              </div>

              <Rating
                rating={item.average_rating}
                reviewCount={item.review_count}
                size="sm"
                className="shrink-0"
              />
            </div>

            {/* Meta row */}
            <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-sm text-brand-900/65">
              {item.location && (
                <span className="flex items-center gap-1.5">
                  <MapPin
                    className="h-3.5 w-3.5 text-brand-700/40"
                    aria-hidden
                  />
                  {item.location}
                </span>
              )}
              {isLawyer && item.years_of_experience > 0 && (
                <span className="flex items-center gap-1.5">
                  <span
                    className="h-1 w-1 rounded-full bg-brand-700/25"
                    aria-hidden
                  />
                  {item.years_of_experience}{' '}
                  {item.years_of_experience === 1 ? 'year' : 'years'} of
                  practice
                </span>
              )}
              {!isLawyer && item.year_established && (
                <span className="flex items-center gap-1.5">
                  <span
                    className="h-1 w-1 rounded-full bg-brand-700/25"
                    aria-hidden
                  />
                  Established {item.year_established}
                </span>
              )}
              {isLawyer && item.remote_consultation_available && (
                <span className="flex items-center gap-1.5 text-brand-700">
                  <Video className="h-3.5 w-3.5" aria-hidden />
                  Remote consultations
                </span>
              )}
            </div>

            {/* Every directory reference we looked at puts the action on the
                row. The card was clickable with nothing saying so — and
                "contact" was only reachable one page deeper. */}
            <div className="mt-4 flex flex-wrap items-center gap-2">
              <ContactButton
                caption={false}
                target={{ id: item.id, type: item.type, name: item.name }}
                className="h-9"
              />
              <Button
                asChild
                variant="outline"
                className="h-9 border-brand-800/15 text-brand-900 hover:bg-brand-50"
              >
                <Link to={href}>View profile</Link>
              </Button>
            </div>

            {/* Practice areas */}
            {areas.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {areas.map((area) => (
                  <Badge
                    key={area.slug}
                    variant="secondary"
                    className="border border-brand-700/15 bg-brand-500/10 font-normal text-brand-900/75"
                  >
                    {area.name}
                  </Badge>
                ))}
                {hiddenAreaCount > 0 && (
                  <Badge
                    variant="secondary"
                    className="border border-brand-700/10 bg-transparent font-normal text-brand-900/65"
                  >
                    +{hiddenAreaCount} more
                  </Badge>
                )}
              </div>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
