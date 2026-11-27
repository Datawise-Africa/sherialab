/**
 * Shared chrome for the onboarding wizard.
 *
 * The panel here renders `submission_errors` straight from the server. That
 * list is a live checklist which recomputes on every PATCH, so the UI never
 * decides for itself whether a profile is complete — duplicating those rules in
 * JS is how the two drift apart and a lawyer gets told they're ready when the
 * API disagrees.
 */

import type { ReactNode } from 'react';
import { Check, CircleAlert, Lock } from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import type { ProfileStatus } from '~/lib/types/marketplace';
import { cn } from '~/lib/utils';

export interface WizardStep {
  key: string;
  label: string;
}

export const LAWYER_STEPS: WizardStep[] = [
  { key: 'personal', label: 'About you' },
  { key: 'professional', label: 'Practice' },
  { key: 'areas', label: 'Areas of law' },
  { key: 'location', label: 'Location & languages' },
  { key: 'history', label: 'Experience' },
  { key: 'documents', label: 'Verification' },
  { key: 'review', label: 'Review & submit' },
];

/**
 * Status copy, kept in one place because the wrong words here are a
 * misrepresentation: nothing the advocate does publishes their own profile —
 * approval is always an administrator's act.
 */
const STATUS_BANNER: Record<
  ProfileStatus,
  { tone: string; title: string; body: string } | null
> = {
  draft: null,
  submitted: {
    tone: 'border-sky-200 bg-sky-50/70 text-sky-900',
    title: "We're reviewing your profile",
    body: 'Our team checks every advocate before publishing. You cannot edit while a review is in progress.',
  },
  under_review: {
    tone: 'border-sky-200 bg-sky-50/70 text-sky-900',
    title: 'Your profile is under review',
    body: 'An administrator is looking at your credentials now. You cannot edit while a review is in progress.',
  },
  approved: {
    tone: 'border-emerald-200 bg-emerald-50/70 text-emerald-900',
    title: 'Your profile is live',
    body: 'Clients can find and contact you. Edits stay live — they do not need re-approval.',
  },
  rejected: {
    tone: 'border-rose-200 bg-rose-50/70 text-rose-900',
    title: 'Your profile was not approved',
    body: 'Our team has been in touch with the reason. Update the details below and resubmit.',
  },
  suspended: {
    tone: 'border-amber-200 bg-amber-50/70 text-amber-900',
    title: 'Your profile is suspended',
    body: 'It is not visible on the marketplace. Please contact support to resolve this.',
  },
};

/**
 * Takes the narrowest shape it uses rather than a whole profile, so the lawyer
 * and firm wizards can share it — they have different payloads but the same
 * status lifecycle.
 */
export function ProfileStatusBanner({
  profile,
}: Readonly<{ profile: { status: ProfileStatus } }>) {
  const banner = STATUS_BANNER[profile.status];
  if (!banner) return null;

  return (
    <Card className={cn('mb-6 border', banner.tone)}>
      <CardContent className="p-5">
        <p className="text-sm font-medium">{banner.title}</p>
        <p className="mt-1 text-sm opacity-85">{banner.body}</p>
      </CardContent>
    </Card>
  );
}

export function ReadOnlyNotice() {
  return (
    <Alert className="mb-6">
      <Lock className="h-4 w-4" />
      <AlertDescription>
        Your profile is locked while it is being reviewed. You&apos;ll be able
        to edit it again once the review finishes.
      </AlertDescription>
    </Alert>
  );
}

export function StepNav({
  steps,
  activeKey,
  onSelect,
}: Readonly<{
  steps: WizardStep[];
  activeKey: string;
  onSelect: (key: string) => void;
}>) {
  const activeIndex = steps.findIndex((step) => step.key === activeKey);

  return (
    <nav aria-label="Onboarding steps">
      <ol className="space-y-1">
        {steps.map((step, index) => {
          const isActive = step.key === activeKey;
          const isDone = index < activeIndex;

          return (
            <li key={step.key}>
              <button
                type="button"
                onClick={() => onSelect(step.key)}
                className={cn(
                  'flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm transition-colors duration-150',
                  isActive
                    ? 'bg-brand-800 text-brand-50'
                    : 'text-brand-900/70 hover:bg-brand-900/5'
                )}
              >
                <span
                  className={cn(
                    'flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px]',
                    isActive && 'bg-brand-50/20 text-brand-50',
                    !isActive &&
                      (isDone
                        ? 'bg-emerald-100 text-emerald-700'
                        : 'bg-brand-900/8 text-brand-900/65')
                  )}
                >
                  {isDone ? <Check className="h-3 w-3" /> : index + 1}
                </span>
                {step.label}
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

/** The server's checklist, rendered verbatim. Shared by both wizards. */
export function SubmissionChecklist({
  profile,
}: Readonly<{ profile: { submission_errors: string[] } }>) {
  const isReady = profile.submission_errors.length === 0;

  return (
    <Card className="border-brand-800/10">
      <CardContent className="p-4">
        <div className="flex items-center gap-2">
          <p className="text-sm font-medium text-brand-950">
            Before you submit
          </p>
          {isReady && (
            <Badge className="bg-emerald-100 text-emerald-800">Ready</Badge>
          )}
        </div>

        {isReady ? (
          <p className="mt-2 text-sm text-brand-900/65">
            Everything required is in place. Submitting sends your profile to
            our team for verification.
          </p>
        ) : (
          <ul className="mt-2 space-y-1.5">
            {profile.submission_errors.map((error) => (
              <li
                key={error}
                className="flex items-start gap-2 text-sm text-brand-900/70"
              >
                <CircleAlert
                  className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-500"
                  aria-hidden
                />
                {error}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

export function StepFrame({
  title,
  description,
  children,
  onBack,
  onNext,
  nextLabel = 'Save and continue',
  isSaving,
  isDisabled,
  error,
}: Readonly<{
  title: string;
  description?: string;
  children: ReactNode;
  onBack?: () => void;
  onNext?: () => void;
  nextLabel?: string;
  isSaving?: boolean;
  isDisabled?: boolean;
  error?: string | null;
}>) {
  return (
    <div>
      <header className="pb-5">
        <h2 className="text-xl font-medium text-brand-950">{title}</h2>
        {description && (
          <p className="mt-1 text-sm text-brand-900/65">{description}</p>
        )}
      </header>

      <div className="space-y-4">{children}</div>

      {error && (
        <Alert variant="destructive" className="mt-5">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {(onBack || onNext) && (
        <div className="mt-7 flex flex-wrap gap-2 border-t border-brand-800/10 pt-5">
          {onBack && (
            <Button variant="ghost" onClick={onBack} disabled={isSaving}>
              Back
            </Button>
          )}
          {onNext && (
            <Button onClick={onNext} disabled={isSaving || isDisabled}>
              {isSaving ? 'Saving…' : nextLabel}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

/** Chip-style multi-select for taxonomy — slugs in, slugs out. */
export function TermToggleGroup({
  terms,
  selected,
  onToggle,
  emptyHint,
}: Readonly<{
  terms: { slug: string; name: string }[];
  selected: string[];
  onToggle: (slug: string) => void;
  emptyHint?: string;
}>) {
  if (terms.length === 0 && emptyHint) {
    return <p className="text-sm text-brand-900/65">{emptyHint}</p>;
  }

  return (
    <div className="flex flex-wrap gap-2">
      {terms.map((term) => {
        const isSelected = selected.includes(term.slug);
        return (
          <button
            key={term.slug}
            type="button"
            aria-pressed={isSelected}
            onClick={() => onToggle(term.slug)}
            className={cn(
              'rounded-full border px-3 py-1.5 text-sm transition-colors duration-150',
              isSelected
                ? 'border-brand-800 bg-brand-800 text-brand-50'
                : 'border-brand-800/15 text-brand-900/75 hover:border-brand-800/35'
            )}
          >
            {term.name}
          </button>
        );
      })}
    </div>
  );
}
