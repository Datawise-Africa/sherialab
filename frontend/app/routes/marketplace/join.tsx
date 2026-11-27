/**
 * `/join-marketplace` — apply as an advocate or a law firm.
 *
 * No account required, and none is created here. An administrator verifies the
 * credential — a practising number for an advocate, a KRA PIN plus one number
 * per listed advocate for a firm — against the Law Society of Kenya roll, and
 * approval is what mints the login and publishes the profile.
 *
 * There is deliberately no "lawyer" option beside "advocate". A practising
 * number is the only credential the platform can check; inviting someone
 * without one to apply would mean failing them at review.
 *
 * One page, not a wizard. The form is short enough that splitting it into
 * steps would add navigation without removing any work — the six-step wizard
 * this replaced is exactly what the sprint set out to delete.
 */

import { useState } from 'react';
import {
  useForm,
  type Control,
  type FieldPath,
  type FieldValues,
  type UseFormReturn,
} from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link } from 'react-router';
import {
  ArrowLeft,
  Building2,
  CheckCircle2,
  Loader2,
  Scale,
  ShieldCheck,
} from 'lucide-react';
import { toastUtils } from '~/lib/utils/toast';

import {
  CheckboxField,
  FormSelectField,
  FormTextField,
} from '~/components/form-fields';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Form } from '~/components/ui/form';
import type { SelectOption } from '~/components/ui/async-select';
import {
  useCountiesQuery,
  usePracticeAreasQuery,
} from '~/features/marketplace';
import { useSubmitApplicationMutation } from '~/features/marketplace/applications';
import { getApiErrorMessage } from '~/lib/api/errors';
import {
  MINIMUM_FIRM_ADVOCATES,
  advocateApplicationSchema,
  firmApplicationSchema,
  type AdvocateApplicationInput,
  type FirmApplicationInput,
} from '~/lib/schema/marketplace.schema';
import type {
  ApplicantType,
  ApplicationReceipt,
} from '~/lib/types/marketplace';
import { generateSEOTags } from '~/lib/utils/seo';
import { cn } from '~/lib/utils';

import { RosterEditor } from './_components/roster-editor';

export function meta() {
  return generateSEOTags({
    title: 'Join the Sheria Lab Marketplace',
    description:
      'Apply to list your practice on Sheria Lab. Free for verified advocates and law firms in Kenya.',
    url: '/join-marketplace',
    keywords: 'join legal marketplace Kenya, list law firm, advocate listing',
  });
}

const TYPES: {
  value: ApplicantType;
  icon: typeof Scale;
  title: string;
  blurb: string;
}[] = [
  {
    value: 'advocate',
    icon: Scale,
    title: 'I am an advocate',
    blurb:
      'You practise on your own account. We verify your practising number with the Law Society of Kenya.',
  },
  {
    value: 'firm',
    icon: Building2,
    title: 'We are a law firm',
    blurb:
      'You represent a registered practice with two or more advocates. We verify the firm’s KRA PIN and each advocate you list.',
  },
];

/** Ids come back numeric; the form keeps them as strings until submit. */
const toOptions = (
  terms: { id: number; name: string }[] = []
): SelectOption[] =>
  terms.map((term) => ({ label: term.name, value: String(term.id) }));

export default function JoinMarketplacePage() {
  const [applicantType, setApplicantType] = useState<ApplicantType | null>(
    null
  );
  const [receipt, setReceipt] = useState<ApplicationReceipt | null>(null);

  const { data: practiceAreas } = usePracticeAreasQuery();
  const { data: counties } = useCountiesQuery();
  const practiceAreaOptions = toOptions(practiceAreas);
  const countyOptions = toOptions(counties);

  if (receipt) return <SubmittedPanel receipt={receipt} />;

  return (
    <div className="min-h-screen bg-brand-50/40 px-4 py-10">
      <div className="mx-auto w-full max-w-3xl">
        <Link
          to="/"
          className="mb-6 inline-flex items-center gap-1.5 text-sm text-brand-900/65 transition-colors hover:text-brand-700"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden />
          Back to Sheria Lab
        </Link>

        <header className="mb-8">
          <h1 className="text-3xl font-bold text-brand-900">
            Join the marketplace
          </h1>
          <p className="mt-2 max-w-2xl text-brand-900/65">
            List your practice so clients can find and contact you. It is free,
            and there is nothing to upload — we verify you against the Law
            Society of Kenya roll.
          </p>
        </header>

        <fieldset className="mb-8">
          <legend className="sr-only">Who is applying</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            {TYPES.map((option) => {
              const Icon = option.icon;
              const selected = applicantType === option.value;
              return (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => setApplicantType(option.value)}
                  className={cn(
                    'rounded-xl border p-5 text-left transition-all',
                    selected
                      ? 'border-brand-600 bg-white shadow-md ring-1 ring-brand-600'
                      : 'border-brand-900/12 bg-white/60 hover:border-brand-400 hover:bg-white'
                  )}
                >
                  <Icon
                    className={cn(
                      'mb-3 h-6 w-6',
                      selected ? 'text-brand-600' : 'text-brand-900/65'
                    )}
                    aria-hidden
                  />
                  <span className="block font-semibold text-brand-900">
                    {option.title}
                  </span>
                  <span className="mt-1 block text-sm text-brand-900/65">
                    {option.blurb}
                  </span>
                </button>
              );
            })}
          </div>
        </fieldset>

        {applicantType === 'advocate' ? (
          <AdvocateForm
            practiceAreaOptions={practiceAreaOptions}
            countyOptions={countyOptions}
            onSubmitted={setReceipt}
          />
        ) : null}

        {applicantType === 'firm' ? (
          <FirmForm
            practiceAreaOptions={practiceAreaOptions}
            countyOptions={countyOptions}
            onSubmitted={setReceipt}
          />
        ) : null}
      </div>
    </div>
  );
}

// ── Shared chrome ───────────────────────────────────────────────────────────

/**
 * Consent, plus the honeypot that rides with it.
 *
 * The applicant hands over a name, an email, a phone number and a practising
 * number, and until now agreed to nothing. There is no Terms of Service
 * document yet, so this is the privacy policy alone (see X1).
 *
 * `website` is positioned off-screen rather than `display:none` — some bots
 * skip hidden inputs — and marked `aria-hidden` with `tabIndex={-1}` so no
 * keyboard or screen-reader user can land in it by accident.
 */
function ApplicationConsent<T extends FieldValues>({
  form,
}: Readonly<{ form: UseFormReturn<T> }>) {
  return (
    <>
      <CheckboxField
        form={form}
        name={'accept_privacy' as FieldPath<T>}
        label="I have read the privacy policy"
        description="We use these details to verify you against the Law Society roll and to contact you about this application."
      />
      <div className="absolute left-[-9999px] top-auto h-px w-px overflow-hidden">
        <label htmlFor="application-website">Leave this field empty</label>
        <input
          id="application-website"
          type="text"
          tabIndex={-1}
          autoComplete="off"
          aria-hidden
          {...form.register('website' as FieldPath<T>)}
        />
      </div>
    </>
  );
}

type FormShellProps = Readonly<{
  title: string;
  children: React.ReactNode;
  pending: boolean;
  /** The consent tick and the honeypot, both owned by the concrete form. */
  consent: React.ReactNode;
}>;

function FormShell({ title, children, pending, consent }: FormShellProps) {
  return (
    <Card className="border-brand-900/10">
      <CardContent className="space-y-6 p-6">
        <h2 className="text-lg font-semibold text-brand-900">{title}</h2>
        {children}

        <div className="border-t border-brand-900/10 pt-5">{consent}</div>

        <div className="flex flex-col gap-3 border-t border-brand-900/10 pt-5 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
          <p className="text-xs text-brand-900/65">
            We will email you once an administrator has reviewed your
            application.
          </p>
          <Button
            type="submit"
            disabled={pending}
            className="w-full sm:w-auto sm:min-w-40"
          >
            {pending ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden />
                Submitting…
              </>
            ) : (
              'Submit application'
            )}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

type FormProps = Readonly<{
  practiceAreaOptions: SelectOption[];
  countyOptions: SelectOption[];
  onSubmitted: (receipt: ApplicationReceipt) => void;
}>;

/**
 * Shared contact + location fields, identical on both application shapes.
 *
 * Generic over the two form types rather than typed as `any`: constraining to
 * the fields it actually touches keeps `control` and every `name` checked,
 * so renaming a schema field breaks the build instead of silently binding to
 * nothing.
 */
type ContactFieldValues = {
  contact_email: string;
  contact_phone: string;
  county: string;
  city: string;
};

/**
 * Practice areas are deliberately absent here.
 *
 * An advocate applies for themselves and says what they practise. A firm's
 * practice areas are read off the advocates on its roster — the firm never
 * states its own — so a field shared by both forms would be a field one of
 * them has to remember to ignore.
 */
function ContactFields<T extends FieldValues & ContactFieldValues>({
  control,
  countyOptions,
  disabled,
  emailLabel,
}: Readonly<{
  control: Control<T>;
  countyOptions: SelectOption[];
  disabled: boolean;
  emailLabel: string;
}>) {
  const field = (key: keyof ContactFieldValues) => key as FieldPath<T>;

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <FormTextField
        control={control}
        name={field('contact_email')}
        label={emailLabel}
        type="email"
        placeholder="you@example.com"
        disabled={disabled}
        required
      />
      <FormTextField
        control={control}
        name={field('contact_phone')}
        label="Phone number"
        placeholder="+254 7…"
        disabled={disabled}
      />
      <FormSelectField
        control={control}
        name={field('county')}
        label="County"
        placeholder="Select a county"
        options={countyOptions}
        disabled={disabled}
      />
      <FormTextField
        control={control}
        name={field('city')}
        label="Town or city"
        placeholder="e.g. Nairobi"
        disabled={disabled}
      />
    </div>
  );
}

// ── Advocate ────────────────────────────────────────────────────────────────

function AdvocateForm({
  practiceAreaOptions,
  countyOptions,
  onSubmitted,
}: FormProps) {
  const submit = useSubmitApplicationMutation();

  const form = useForm<AdvocateApplicationInput>({
    resolver: zodResolver(advocateApplicationSchema),
    defaultValues: {
      contact_email: '',
      contact_phone: '',
      first_name: '',
      middle_name: '',
      last_name: '',
      practising_number: '',
      practice_areas: [],
      county: '',
      city: '',
      website: '',
    },
  });

  const handleSubmit = form.handleSubmit(async (values) => {
    try {
      const receipt = await submit.mutateAsync({
        applicant_type: 'advocate',
        contact_email: values.contact_email,
        contact_phone: values.contact_phone,
        first_name: values.first_name,
        middle_name: values.middle_name,
        last_name: values.last_name,
        practising_number: values.practising_number,
        practice_areas: values.practice_areas.map(Number),
        county: values.county ? Number(values.county) : null,
        city: values.city,
        accept_privacy: values.accept_privacy,
        website: values.website,
      });
      onSubmitted(receipt);
    } catch (error) {
      toastUtils.error(
        'Your application was not sent',
        getApiErrorMessage(error)
      );
    }
  });

  return (
    <Form {...form}>
      <form onSubmit={handleSubmit} noValidate>
        <FormShell
          title="Your details"
          pending={submit.isPending}
          consent={<ApplicationConsent form={form} />}
        >
          <div className="grid gap-4 sm:grid-cols-3">
            <FormTextField
              control={form.control}
              name="first_name"
              label="First name"
              disabled={submit.isPending}
              required
            />
            <FormTextField
              control={form.control}
              name="middle_name"
              label="Middle name"
              disabled={submit.isPending}
            />
            <FormTextField
              control={form.control}
              name="last_name"
              label="Last name"
              disabled={submit.isPending}
              required
            />
          </div>

          <div>
            <FormTextField
              control={form.control}
              name="practising_number"
              label="Practising number"
              placeholder="e.g. LSK/2019/04412"
              disabled={submit.isPending}
              required
            />
            <p className="mt-1.5 text-xs text-brand-900/65">
              Exactly as it appears on the Law Society of Kenya roll — this is
              what we verify you against.
            </p>
          </div>

          <FormSelectField
            control={form.control}
            name="practice_areas"
            label="Areas of practice"
            placeholder="Select the areas you practise"
            options={practiceAreaOptions}
            disabled={submit.isPending}
            multiple
            required
          />

          <ContactFields
            control={form.control}
            countyOptions={countyOptions}
            disabled={submit.isPending}
            emailLabel="Email address"
          />
        </FormShell>
      </form>
    </Form>
  );
}

// ── Firm ────────────────────────────────────────────────────────────────────

function FirmForm({
  practiceAreaOptions,
  countyOptions,
  onSubmitted,
}: FormProps) {
  const submit = useSubmitApplicationMutation();

  const form = useForm<FirmApplicationInput>({
    resolver: zodResolver(firmApplicationSchema),
    defaultValues: {
      contact_email: '',
      contact_phone: '',
      firm_name: '',
      kra_pin: '',
      county: '',
      city: '',
      // The form opens with the minimum a firm can submit, so the rule is
      // visible as two rows to fill rather than as an error after trying.
      roster: Array.from({ length: MINIMUM_FIRM_ADVOCATES }, () => ({
        full_name: '',
        practising_number: '',
        practice_areas: [],
        focus: '',
      })),
      website: '',
    },
  });

  const handleSubmit = form.handleSubmit(async (values) => {
    try {
      const receipt = await submit.mutateAsync({
        applicant_type: 'firm',
        contact_email: values.contact_email,
        contact_phone: values.contact_phone,
        firm_name: values.firm_name,
        kra_pin: values.kra_pin,
        // No practice areas: the firm is listed under what the advocates on
        // its roster practise, which the server derives from them.
        county: values.county ? Number(values.county) : null,
        city: values.city,
        roster: values.roster.map((entry) => ({
          full_name: entry.full_name,
          practising_number: entry.practising_number,
          practice_areas: entry.practice_areas.map(Number),
          focus: entry.focus,
        })),
        accept_privacy: values.accept_privacy,
        website: values.website,
      });
      onSubmitted(receipt);
    } catch (error) {
      toastUtils.error(
        'Your application was not sent',
        getApiErrorMessage(error)
      );
    }
  });

  return (
    <Form {...form}>
      <form onSubmit={handleSubmit} noValidate>
        <FormShell
          title="Firm details"
          pending={submit.isPending}
          consent={<ApplicationConsent form={form} />}
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <FormTextField
              control={form.control}
              name="firm_name"
              label="Registered name"
              placeholder="e.g. Mwangi & Company Advocates"
              disabled={submit.isPending}
              required
            />
            <FormTextField
              control={form.control}
              name="kra_pin"
              label="KRA PIN"
              placeholder="e.g. P051234567X"
              disabled={submit.isPending}
              required
            />
          </div>

          <ContactFields
            control={form.control}
            countyOptions={countyOptions}
            disabled={submit.isPending}
            emailLabel="Firm email address"
          />

          <div className="border-t border-brand-900/10 pt-6">
            <RosterEditor
              practiceAreaOptions={practiceAreaOptions}
              disabled={submit.isPending}
            />
          </div>
        </FormShell>
      </form>
    </Form>
  );
}

// ── After submission ────────────────────────────────────────────────────────

function SubmittedPanel({
  receipt,
}: Readonly<{ receipt: ApplicationReceipt }>) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-brand-50/40 px-4 py-12">
      <Card className="w-full max-w-lg border-brand-900/10">
        <CardContent className="p-8 text-center">
          <CheckCircle2
            className="mx-auto mb-4 h-12 w-12 text-emerald-600"
            aria-hidden
          />
          <h1 className="text-2xl font-bold text-brand-900">
            Application received
          </h1>
          <p className="mt-3 text-brand-900/65">
            Thank you, {receipt.display_name}. We have emailed a confirmation to{' '}
            <span className="font-medium text-brand-900">
              {receipt.contact_email}
            </span>
            .
          </p>

          <div className="mt-6 rounded-lg bg-brand-50 p-4 text-left">
            <p className="flex items-center gap-2 text-sm font-medium text-brand-900">
              <ShieldCheck className="h-4 w-4" aria-hidden />
              What happens next
            </p>
            <p className="mt-2 text-sm text-brand-900/65">
              An administrator verifies your details against the Law Society of
              Kenya roll. Once approved, you will get an email with a link to
              set your password and open your dashboard — your profile goes live
              at the same moment.
            </p>
          </div>

          <p className="mt-6 text-xs text-brand-900/65">
            Your reference is{' '}
            <span className="font-mono font-medium text-brand-900/75">
              {receipt.id}
            </span>
            . Keep it if you need to ask us about this application.
          </p>

          <Button asChild variant="outline" className="mt-6">
            <Link to="/">Back to Sheria Lab</Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
