/**
 * The shell every auth screen sits in.
 *
 * Two columns on desktop: the form on the left, and on the right the things
 * that used to be stacked *underneath* it — what the product is, and the
 * separate door advocates and firms come through. Below `lg` the second column
 * collapses to a single line under the form, because on a phone a person came
 * here to sign in, not to read.
 *
 * One component rather than a wrapper per page: login, register, forgot
 * password, verification and activation were four different visual languages
 * for the same moment, which is what made the flow feel like it changed hands
 * halfway through.
 */

import type { ReactNode } from 'react';
import { href, Link } from 'react-router';
import { ArrowLeft, ArrowRight, BriefcaseBusiness, Scale } from 'lucide-react';

import { useFeatures } from '~/lib/features';

const proofPoints = [
  '5,565 decided cases and the full Constitution, searchable',
  'Every answer traced to the judgment or article it came from',
  'Built for Kenyan law, not adapted from somewhere else',
];

export function AuthLayout({
  title,
  subtitle,
  children,
  showProfessionalRoute = true,
}: Readonly<{
  title: string;
  subtitle?: string;
  children: ReactNode;
  /** Off for screens reached *after* an account exists — verification, activation. */
  showProfessionalRoute?: boolean;
}>) {
  const { marketplace } = useFeatures();
  const professionalRoute = marketplace && showProfessionalRoute;

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="flex flex-col bg-white px-4 py-8 sm:px-8">
        <Link
          to={href('/')}
          className="inline-flex w-fit items-center gap-2 text-sm text-brand-900/70 transition-colors hover:text-brand-950"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden />
          Back to Sheria Lab
        </Link>

        <div className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-md">
            <div className="mb-8">
              <h1 className="text-3xl font-semibold tracking-tight text-brand-950">
                {title}
              </h1>
              {subtitle && <p className="mt-2 text-brand-900/70">{subtitle}</p>}
            </div>

            {children}

            {professionalRoute && (
              <div className="mt-8 rounded-xl border border-brand-900/10 bg-brand-50/60 p-4 lg:hidden">
                <p className="text-sm font-medium text-brand-950">
                  Are you an advocate or a law firm?
                </p>
                <Link
                  to={href('/join-marketplace')}
                  className="mt-1 inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline"
                >
                  Join the marketplace
                  <ArrowRight className="h-4 w-4" aria-hidden />
                </Link>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* The second column carries what the page used to bury below the fold.
          Hidden rather than reflowed on small screens — see the note above. */}
      <aside className="hidden flex-col justify-center bg-brand-950 px-12 py-16 text-brand-50 lg:flex">
        <div className="max-w-md">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl border border-brand-200/15 bg-brand-400/10">
            <Scale className="h-5 w-5 text-brand-100" aria-hidden />
          </span>

          <p className="mt-6 text-2xl font-light leading-snug tracking-tight">
            Kenyan law,{' '}
            <span className="font-semibold text-gold-300">
              answered with authority
            </span>
          </p>

          <ul className="mt-8 space-y-3">
            {proofPoints.map((point) => (
              <li key={point} className="flex gap-3 text-sm text-brand-100/85">
                <span
                  className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-gold-400"
                  aria-hidden
                />
                {point}
              </li>
            ))}
          </ul>

          {professionalRoute && (
            <div className="mt-10 rounded-2xl border border-brand-200/10 bg-brand-400/10 p-5">
              <div className="flex items-start gap-3">
                <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-400/15">
                  <BriefcaseBusiness
                    className="h-4 w-4 text-brand-100"
                    aria-hidden
                  />
                </span>
                <div>
                  <p className="font-semibold">
                    Are you an advocate or a law firm?
                  </p>
                  <p className="mt-1 text-sm text-brand-100/80">
                    Advocates and firms do not sign up here — you apply, and we
                    verify your practising number with the Law Society of Kenya.
                    Nothing to upload.
                  </p>
                  <Link
                    to={href('/join-marketplace')}
                    className="mt-3 inline-flex items-center gap-1.5 text-sm font-semibold text-gold-300 hover:underline"
                  >
                    Join the marketplace
                    <ArrowRight className="h-4 w-4" aria-hidden />
                  </Link>
                </div>
              </div>
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
