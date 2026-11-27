/**
 * The advocate's own profile editor — the Profile tab.
 *
 * Two halves, deliberately separated on screen:
 *
 *   Verified — name, practising number, practice areas. Checked against the
 *   Law Society of Kenya roll at approval and rejected by the server if sent
 *   back changed. They are shown as fixed values with a line explaining who
 *   changes them, because an input that accepts typing and silently discards
 *   it is worse than no input at all.
 *
 *   Yours — everything descriptive. Editable so a profile does not go stale
 *   waiting on an administrator.
 */

import { useEffect } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link } from 'react-router';
import { Loader2, Lock, Save } from 'lucide-react';

import {
  FormNumberField,
  FormSelectField,
  FormTextField,
  FormTextareaField,
} from '~/components/form-fields';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Form } from '~/components/ui/form';
import { Switch } from '~/components/ui/switch';
import type { SelectOption } from '~/components/ui/async-select';
import {
  useCountiesQuery,
  useLanguagesQuery,
  usePracticeAreasQuery,
  usePositionsQuery,
  useSpecializationsQuery,
  useUpdateLawyerProfileMutation,
} from '~/features/marketplace';
import { getApiErrorMessage } from '~/lib/api/errors';
import {
  advocateProfileSchema,
  type AdvocateProfileInput,
} from '~/lib/schema/marketplace.schema';
import type { MyLawyerProfile } from '~/lib/types/marketplace';
import { toastUtils } from '~/lib/utils/toast';

type Term = { slug: string; name: string };
const toOptions = (terms: Term[] = []): SelectOption[] =>
  terms.map((t) => ({ label: t.name, value: t.slug }));

export function AdvocateProfileForm({
  profile,
}: Readonly<{ profile: MyLawyerProfile }>) {
  const update = useUpdateLawyerProfileMutation();

  const { data: positions } = usePositionsQuery();
  const { data: languages } = useLanguagesQuery();
  const { data: counties } = useCountiesQuery();
  // Specializations are constrained to the advocate's practice areas, which the
  // server owns — so the list is fetched unfiltered and the server has the
  // final say on any that do not belong.
  const { data: specializations } = useSpecializationsQuery();

  const form = useForm<AdvocateProfileInput>({
    resolver: zodResolver(advocateProfileSchema),
    defaultValues: {
      display_name: profile.display_name ?? '',
      professional_title: profile.professional_title ?? '',
      tagline: profile.tagline ?? '',
      biography: profile.biography ?? '',
      phone_number: profile.phone_number ?? '',
      position: profile.position ?? '',
      years_of_experience: profile.years_of_experience ?? 0,
      specializations: profile.specializations ?? [],
      languages: profile.languages ?? [],
      county: profile.county ?? '',
      city: profile.city ?? '',
      office_area: profile.office_area ?? '',
      physical_address: profile.physical_address ?? '',
      remote_consultation_available:
        profile.remote_consultation_available ?? false,
    },
  });

  // A save returns the refreshed profile, and the query cache is seeded with
  // it — reset so the form's dirty state matches what is actually stored.
  useEffect(() => {
    form.reset({
      display_name: profile.display_name ?? '',
      professional_title: profile.professional_title ?? '',
      tagline: profile.tagline ?? '',
      biography: profile.biography ?? '',
      phone_number: profile.phone_number ?? '',
      position: profile.position ?? '',
      years_of_experience: profile.years_of_experience ?? 0,
      specializations: profile.specializations ?? [],
      languages: profile.languages ?? [],
      county: profile.county ?? '',
      city: profile.city ?? '',
      office_area: profile.office_area ?? '',
      physical_address: profile.physical_address ?? '',
      remote_consultation_available:
        profile.remote_consultation_available ?? false,
    });
    // Only re-seed when the stored profile actually changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [profile]);

  const onSubmit = form.handleSubmit(async (values) => {
    try {
      await update.mutateAsync({
        ...values,
        position: values.position || null,
        county: values.county || null,
      });
      toastUtils.success('Profile saved', 'Your public profile is updated.');
    } catch (error) {
      toastUtils.error(
        'Those changes were not saved',
        getApiErrorMessage(error)
      );
    }
  });

  const editable = profile.is_editable;

  return (
    <div className="space-y-6">
      <VerifiedPanel profile={profile} />

      {!editable && (
        <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          Your profile is locked while its status is{' '}
          <strong>{profile.status.replace('_', ' ')}</strong>. It can be edited
          again once that changes.
        </p>
      )}

      <Form {...form}>
        <form onSubmit={onSubmit} noValidate>
          <Card className="border-brand-800/10">
            <CardContent className="space-y-6 p-6">
              <Section title="How you appear">
                <FormTextField
                  control={form.control}
                  name="display_name"
                  label="Display name"
                  placeholder={profile.full_name}
                  disabled={!editable}
                />
                <FormTextField
                  control={form.control}
                  name="professional_title"
                  label="Professional title"
                  placeholder="e.g. Advocate of the High Court of Kenya"
                  disabled={!editable}
                />
              </Section>

              <FormTextField
                control={form.control}
                name="tagline"
                label="Headline"
                placeholder="e.g. Employment law for Kenyan workers"
                disabled={!editable}
              />

              <FormTextareaField
                control={form.control}
                name="biography"
                label="Biography"
                placeholder="How you work, who you help, and what you are known for."
                disabled={!editable}
              />

              <Section title="Practice">
                <FormSelectField
                  control={form.control}
                  name="position"
                  label="Position"
                  placeholder="Select a position"
                  options={toOptions(positions)}
                  disabled={!editable}
                />
                <FormNumberField
                  control={form.control}
                  name="years_of_experience"
                  label="Years of experience"
                  disabled={!editable}
                />
                <FormSelectField
                  control={form.control}
                  name="specializations"
                  label="Specialisations"
                  placeholder="Select specialisations"
                  options={toOptions(specializations)}
                  disabled={!editable}
                  multiple
                />
                <FormSelectField
                  control={form.control}
                  name="languages"
                  label="Languages"
                  placeholder="Select languages"
                  options={toOptions(languages)}
                  disabled={!editable}
                  multiple
                />
              </Section>

              <Section title="Where clients find you">
                <FormSelectField
                  control={form.control}
                  name="county"
                  label="County"
                  placeholder="Select a county"
                  options={toOptions(counties)}
                  disabled={!editable}
                />
                <FormTextField
                  control={form.control}
                  name="city"
                  label="Town or city"
                  disabled={!editable}
                />
                <FormTextField
                  control={form.control}
                  name="office_area"
                  label="Office area"
                  placeholder="e.g. Upper Hill"
                  disabled={!editable}
                />
                <FormTextField
                  control={form.control}
                  name="phone_number"
                  label="Phone number"
                  placeholder="+254 7…"
                  disabled={!editable}
                />
              </Section>

              <FormTextField
                control={form.control}
                name="physical_address"
                label="Physical address"
                placeholder="Building, street"
                disabled={!editable}
              />

              <div className="flex items-start gap-3 rounded-lg border border-brand-800/10 p-4">
                <Switch
                  checked={form.watch('remote_consultation_available')}
                  onCheckedChange={(v) =>
                    form.setValue('remote_consultation_available', v, {
                      shouldDirty: true,
                    })
                  }
                  disabled={!editable}
                  aria-label="Available for remote consultation"
                />
                <span>
                  <span className="block text-sm font-medium text-brand-950">
                    Available for remote consultation
                  </span>
                  <span className="mt-0.5 block text-xs text-brand-900/65">
                    Clients filter on this, so it is worth setting accurately.
                  </span>
                </span>
              </div>

              <div className="flex flex-col gap-3 border-t border-brand-800/10 pt-5 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-xs text-brand-900/65">
                  {form.formState.isDirty
                    ? 'You have unsaved changes.'
                    : 'Everything here is saved.'}
                </p>
                <Button
                  type="submit"
                  disabled={
                    !editable || update.isPending || !form.formState.isDirty
                  }
                  className="w-full sm:w-auto sm:min-w-40"
                >
                  {update.isPending ? (
                    <>
                      <Loader2
                        className="mr-2 h-4 w-4 animate-spin"
                        aria-hidden
                      />
                      Saving…
                    </>
                  ) : (
                    <>
                      <Save className="mr-2 h-4 w-4" aria-hidden />
                      Save changes
                    </>
                  )}
                </Button>
              </div>
            </CardContent>
          </Card>
        </form>
      </Form>
    </div>
  );
}

function Section({
  title,
  children,
}: Readonly<{ title: string; children: React.ReactNode }>) {
  return (
    <fieldset>
      <legend className="mb-3 text-sm font-semibold text-brand-900">
        {title}
      </legend>
      <div className="grid gap-4 sm:grid-cols-2">{children}</div>
    </fieldset>
  );
}

/** The fields an administrator owns, shown as facts rather than inputs. */
function VerifiedPanel({ profile }: Readonly<{ profile: MyLawyerProfile }>) {
  // The profile serialises taxonomy by slug; the reader wants the name.
  const { data: areas } = usePracticeAreasQuery();
  const nameFor = (slug: string) =>
    areas?.find((a) => a.slug === slug)?.name ?? slug;

  const rows: [string, string][] = [
    ['Registered name', profile.full_name || '—'],
    ['Practising number', profile.practising_number || '—'],
    [
      'Practice areas',
      profile.practice_areas.length
        ? profile.practice_areas.map(nameFor).join(', ')
        : '—',
    ],
  ];

  return (
    <Card className="border-brand-800/10 bg-brand-50/40">
      <CardContent className="p-5">
        <p className="flex items-center gap-2 text-sm font-semibold text-brand-900">
          <Lock className="h-4 w-4" aria-hidden />
          Verified details
        </p>
        <p className="mt-1 text-xs text-brand-900/65">
          Checked against the Law Society of Kenya roll when your application
          was approved. Ask an administrator to change any of these — that is
          what keeps your listing meaningful.
        </p>

        <dl className="mt-4 grid gap-3 sm:grid-cols-3">
          {rows.map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs text-brand-900/65">{label}</dt>
              <dd className="mt-0.5 text-sm font-medium text-brand-950">
                {value}
              </dd>
            </div>
          ))}
        </dl>

        {profile.is_public && (
          <Button asChild variant="ghost" size="sm" className="mt-3 -ml-2">
            <Link to={`/lawyers/${profile.id}`}>View public profile</Link>
          </Button>
        )}
      </CardContent>
    </Card>
  );
}
