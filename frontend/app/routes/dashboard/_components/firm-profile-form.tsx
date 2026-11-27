/**
 * The firm administrator's profile editor — the Profile tab of `/dashboard/firm`.
 *
 * Same split as the advocate's editor, for the same reason: the registered
 * name and the KRA PIN were checked when the application was approved and are
 * rejected by the server if sent back changed, so they are shown as facts
 * rather than inputs. Everything descriptive stays the firm's own to maintain.
 *
 * Practice areas are shown with the roster rather than with the verified
 * details, because that is where they come from: a firm has none of its own,
 * and is listed under whatever its advocates practise. A firm can ask for an
 * advocate to be added, and an administrator verifies the practising number
 * before anyone is listed — so widening what the firm is found under is a
 * request, not an edit.
 */

import { useEffect } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link } from 'react-router';
import { Loader2, Lock, Save, Users } from 'lucide-react';

import {
  FormNumberField,
  FormSelectField,
  FormTextField,
  FormTextareaField,
} from '~/components/form-fields';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { Form } from '~/components/ui/form';
import type { SelectOption } from '~/components/ui/async-select';
import {
  useFirmRosterRequestsQuery,
  useLanguagesQuery,
  usePracticeAreasQuery,
  useSpecializationsQuery,
  useUpdateFirmMutation,
} from '~/features/marketplace';
import { getApiErrorMessage } from '~/lib/api/errors';
import {
  firmProfileSchema,
  type FirmProfileInput,
} from '~/lib/schema/marketplace.schema';
import type { FirmRosterRequest, MyFirm } from '~/lib/types/marketplace';
import { toastUtils } from '~/lib/utils/toast';

import { RosterRequestDialog } from './roster-request-dialog';

type Term = { slug: string; name: string };
const toOptions = (terms: Term[] = []): SelectOption[] =>
  terms.map((t) => ({ label: t.name, value: t.slug }));

const seed = (firm: MyFirm): FirmProfileInput => ({
  trading_name: firm.trading_name ?? '',
  tagline: firm.tagline ?? '',
  about: firm.about ?? '',
  email: firm.email ?? '',
  phone_number: firm.phone_number ?? '',
  website: firm.website ?? '',
  year_established: firm.year_established ?? 0,
  number_of_advocates: firm.number_of_advocates ?? 0,
  specializations: firm.specializations ?? [],
  languages: firm.languages ?? [],
});

export function FirmProfileForm({ firm }: Readonly<{ firm: MyFirm }>) {
  const update = useUpdateFirmMutation(firm.id);
  const { data: languages } = useLanguagesQuery();
  const { data: specializations } = useSpecializationsQuery();

  const form = useForm<FirmProfileInput>({
    resolver: zodResolver(firmProfileSchema),
    defaultValues: seed(firm),
  });

  // A save returns the refreshed firm and seeds the cache with it — reset so
  // the dirty flag reflects what is actually stored.
  useEffect(() => {
    form.reset(seed(firm));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [firm]);

  const onSubmit = form.handleSubmit(async (values) => {
    try {
      await update.mutateAsync({
        ...values,
        // 0 is the form's "not stated"; the API wants null.
        year_established: values.year_established || null,
      });
      toastUtils.success(
        'Firm profile saved',
        'Your public listing is updated.'
      );
    } catch (error) {
      toastUtils.error(
        'Those changes were not saved',
        getApiErrorMessage(error)
      );
    }
  });

  const editable = firm.is_editable;

  return (
    <div className="space-y-6">
      <VerifiedPanel firm={firm} />

      {!editable && (
        <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          This firm is locked while its status is{' '}
          <strong>{firm.status.replace('_', ' ')}</strong>. It can be edited
          again once that changes.
        </p>
      )}

      <Form {...form}>
        <form onSubmit={onSubmit} noValidate>
          <Card className="border-brand-800/10">
            <CardContent className="space-y-6 p-6">
              <Section title="How the firm appears">
                <FormTextField
                  control={form.control}
                  name="trading_name"
                  label="Trading name"
                  placeholder={firm.name}
                  disabled={!editable}
                />
                <FormNumberField
                  control={form.control}
                  name="year_established"
                  label="Year established"
                  disabled={!editable}
                />
              </Section>

              <FormTextField
                control={form.control}
                name="tagline"
                label="Headline"
                placeholder="e.g. Commercial counsel to East African business since 1998"
                disabled={!editable}
              />

              <FormTextareaField
                control={form.control}
                name="about"
                label="About the firm"
                placeholder="What the firm does, who it acts for, and what it is known for."
                disabled={!editable}
              />

              <Section title="Contact">
                <FormTextField
                  control={form.control}
                  name="email"
                  label="Firm email"
                  type="email"
                  disabled={!editable}
                />
                <FormTextField
                  control={form.control}
                  name="phone_number"
                  label="Phone number"
                  placeholder="+254 7…"
                  disabled={!editable}
                />
                <FormTextField
                  control={form.control}
                  name="website"
                  label="Website"
                  type="url"
                  placeholder="https://"
                  disabled={!editable}
                />
                <FormNumberField
                  control={form.control}
                  name="number_of_advocates"
                  label="Advocates at the firm"
                  disabled={!editable}
                />
              </Section>

              <Section title="Practice">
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

              <div className="flex flex-col gap-3 border-t border-brand-800/10 pt-5 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-xs text-brand-900/65">
                  {/* A locked firm cannot save at all, so neither of the other
                      two sentences is true for it — "Everything here is saved"
                      beside a permanently disabled Save button reads as a
                      claim about the form rather than about permission. */}
                  {!editable
                    ? 'Editing is locked while the firm is under review.'
                    : form.formState.isDirty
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

      <RosterPanel firm={firm} />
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

function VerifiedPanel({ firm }: Readonly<{ firm: MyFirm }>) {
  const rows: [string, string][] = [
    ['Registered name', firm.name || '—'],
    ['KRA PIN', firm.kra_pin || '—'],
  ];

  return (
    <Card className="border-brand-800/10 bg-brand-50/40">
      <CardContent className="p-5">
        <p className="flex items-center gap-2 text-sm font-semibold text-brand-900">
          <Lock className="h-4 w-4" aria-hidden />
          Verified details
        </p>
        <p className="mt-1 text-xs text-brand-900/65">
          Checked when the firm's application was approved. Ask an administrator
          to change any of these — that is what keeps the listing meaningful.
        </p>

        <dl className="mt-4 grid gap-3 sm:grid-cols-2">
          {rows.map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs text-brand-900/65">{label}</dt>
              <dd className="mt-0.5 text-sm font-medium text-brand-950">
                {value}
              </dd>
            </div>
          ))}
        </dl>

        {firm.is_public && (
          <Button asChild variant="ghost" size="sm" className="mt-3 -ml-2">
            <Link to={`/firms/${firm.id}`}>View public profile</Link>
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

/**
 * The advocates a firm lists. They hold no accounts — the firm vouches for
 * them, and every practising number was verified before it appeared here.
 *
 * Adding one is a request, not an edit: the roster is the verified list, so a
 * new name goes to an administrator first (see RosterRequestDialog). The
 * firm's practice areas are shown here rather than in a section of their own
 * because they are nothing but the union of these advocates' areas — the way
 * to change what the firm is listed under is to change who practises there.
 */
function RosterPanel({ firm }: Readonly<{ firm: MyFirm }>) {
  const roster = firm.roster ?? [];
  const { data: areas } = usePracticeAreasQuery();
  const nameFor = (slug: string) =>
    areas?.find((a) => a.slug === slug)?.name ?? slug;

  return (
    <Card className="border-brand-800/10">
      <CardContent className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="flex items-center gap-2 text-sm font-semibold text-brand-900">
              <Users className="h-4 w-4" aria-hidden />
              Advocates at your firm
            </p>
            <p className="mt-1 max-w-prose text-xs text-brand-900/65">
              Every practising number here was checked against the Law Society
              of Kenya roll. You can add an advocate at any time — an
              administrator verifies the number before they are listed. To
              remove someone, ask an administrator.
            </p>
          </div>
          <RosterRequestDialog firmId={firm.id} />
        </div>

        <PendingRosterRequests firmId={firm.id} />

        <div className="mt-4 rounded-lg bg-brand-50/60 p-3">
          <p className="text-xs text-brand-900/65">
            Your firm is listed under the areas these advocates practise
          </p>
          {firm.practice_areas.length ? (
            <ul className="mt-2 flex flex-wrap gap-1.5">
              {firm.practice_areas.map((slug) => (
                <li
                  key={slug}
                  className="rounded-full bg-white px-2.5 py-1 text-xs font-medium text-brand-900 ring-1 ring-brand-900/10"
                >
                  {nameFor(slug)}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-sm text-brand-900/65">
              None yet — add a practice area to an advocate to be found in
              search.
            </p>
          )}
        </div>

        {roster.length === 0 ? (
          <p className="mt-4 text-sm text-brand-900/65">
            No advocates were listed.
          </p>
        ) : (
          <ul className="mt-4 space-y-2">
            {roster.map((entry) => (
              <li
                key={entry.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-brand-800/10 p-3"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-brand-950">
                    {entry.full_name}
                  </p>
                  {entry.focus ? (
                    <p className="truncate text-xs text-brand-900/65">
                      {entry.focus}
                    </p>
                  ) : null}
                </div>
                <code className="shrink-0 rounded bg-brand-50 px-2 py-1 font-mono text-xs text-brand-900">
                  {entry.practising_number}
                </code>
                {entry.practice_areas.length ? (
                  <ul className="flex w-full flex-wrap gap-1.5">
                    {entry.practice_areas.map((name) => (
                      <li
                        key={name}
                        className="rounded-full bg-brand-50 px-2 py-0.5 text-xs text-brand-900/80"
                      >
                        {name}
                      </li>
                    ))}
                  </ul>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

/**
 * Advocates the firm has asked for but an administrator has not decided on.
 *
 * Shown above the roster rather than mixed into it: these people are not on
 * the firm's page and must not read as though they are. A rejected request
 * stays visible with its reason, because "nothing happened" is the one
 * outcome a firm cannot act on.
 */
function PendingRosterRequests({ firmId }: Readonly<{ firmId: string }>) {
  const { data } = useFirmRosterRequestsQuery(firmId);
  const requests = (data ?? []).filter((entry) => entry.status !== 'approved');

  if (requests.length === 0) return null;

  return (
    <ul className="mt-4 space-y-2">
      {requests.map((entry) => (
        <li
          key={entry.id}
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-dashed border-brand-800/20 bg-brand-50/40 p-3"
        >
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-brand-950">
              {entry.full_name}
            </p>
            <p className="text-xs text-brand-900/65">{statusLine(entry)}</p>
          </div>
          <code className="shrink-0 rounded bg-white px-2 py-1 font-mono text-xs text-brand-900">
            {entry.practising_number}
          </code>
        </li>
      ))}
    </ul>
  );
}

function statusLine(entry: FirmRosterRequest) {
  if (entry.status === 'rejected') {
    return entry.review_notes
      ? `Not added — ${entry.review_notes}`
      : 'Not added. Ask an administrator if you think this is a mistake.';
  }
  return 'Waiting for an administrator to verify the practising number.';
}
