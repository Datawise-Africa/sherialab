/**
 * The advocates a firm lists on its application.
 *
 * Every row carries a practising number because that is what an administrator
 * checks on the LSK roll — the firm's KRA PIN verifies the firm, and one
 * number per advocate verifies the people. A name with no number is nothing a
 * reviewer can act on, so the field is required rather than optional.
 *
 * These advocates get no accounts. The firm is vouching for them.
 *
 * Their practice areas are the firm's: a firm states none of its own, and its
 * listing shows the union of what the people here practise. That is why the
 * field is required on every row — an advocate with no areas adds nothing to
 * what the firm can be found under.
 */

import { useFieldArray, useFormContext } from 'react-hook-form';
import { Plus, Trash2, UserRoundPlus } from 'lucide-react';

import { FormSelectField, FormTextField } from '~/components/form-fields';
import { Button } from '~/components/ui/button';
import type { SelectOption } from '~/components/ui/async-select';
import {
  MINIMUM_FIRM_ADVOCATES,
  type FirmApplicationInput,
} from '~/lib/schema/marketplace.schema';

const EMPTY_ROW = {
  full_name: '',
  practising_number: '',
  practice_areas: [] as string[],
  focus: '',
};

type Props = Readonly<{
  practiceAreaOptions: SelectOption[];
  disabled?: boolean;
}>;

export function RosterEditor({ practiceAreaOptions, disabled }: Props) {
  const { control, formState } = useFormContext<FirmApplicationInput>();
  const { fields, append, remove } = useFieldArray({
    control,
    name: 'roster',
  });

  // A whole-array error (an empty roster) has nowhere to render inside a row,
  // so it is surfaced here rather than being silently swallowed.
  const rosterError = formState.errors.roster;
  const arrayMessage =
    rosterError && !Array.isArray(rosterError)
      ? String(rosterError.message ?? '')
      : '';

  return (
    <section className="space-y-4">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="flex items-center gap-2 font-semibold text-brand-900">
            <UserRoundPlus className="h-4 w-4" aria-hidden />
            Advocates at the firm
          </h3>
          <p className="mt-1 text-sm text-brand-900/65">
            A firm needs at least two advocates — if you practise on your own,
            apply as an advocate instead. We verify every practising number
            against the Law Society of Kenya roll, so add each advocate exactly
            as they are registered, and the firm is listed under the areas they
            practise.
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={disabled}
          onClick={() => append({ ...EMPTY_ROW })}
        >
          <Plus className="mr-1.5 h-4 w-4" aria-hidden />
          Add advocate
        </Button>
      </header>

      {arrayMessage ? (
        <p className="text-sm font-medium text-destructive">{arrayMessage}</p>
      ) : null}

      <ol className="space-y-4">
        {fields.map((field, index) => (
          <li
            key={field.id}
            className="rounded-lg border border-brand-900/10 bg-white/60 p-4"
          >
            <div className="mb-3 flex items-center justify-between">
              <span className="text-sm font-medium text-brand-900/70">
                Advocate {index + 1}
              </span>
              {fields.length > MINIMUM_FIRM_ADVOCATES ? (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={disabled}
                  onClick={() => remove(index)}
                  aria-label={`Remove advocate ${index + 1}`}
                >
                  <Trash2 className="h-4 w-4 text-destructive" aria-hidden />
                </Button>
              ) : null}
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <FormTextField
                control={control}
                name={`roster.${index}.full_name`}
                label="Full name"
                placeholder="As registered with the LSK"
                disabled={disabled}
                required
              />
              <FormTextField
                control={control}
                name={`roster.${index}.practising_number`}
                label="Practising number"
                placeholder="e.g. LSK/2014/03310"
                disabled={disabled}
                required
              />
              <FormSelectField
                control={control}
                name={`roster.${index}.practice_areas`}
                label="Areas of practice"
                placeholder="Select areas"
                required
                options={practiceAreaOptions}
                disabled={disabled}
                multiple
              />
              <FormTextField
                control={control}
                name={`roster.${index}.focus`}
                label="Speciality or focus"
                placeholder="Optional — e.g. Land and conveyancing"
                disabled={disabled}
              />
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
