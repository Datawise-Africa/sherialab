/**
 * "Add an advocate" — a firm asking for someone to join its roster.
 *
 * Worth being explicit about what this does and does not do, because the
 * difference is the whole point: submitting adds nobody. The roster is the
 * verified list of people a firm says practise there, and it is also what the
 * firm's practice areas are derived from, so an administrator checks the
 * practising number against the Law Society of Kenya roll first. The firm sees
 * a pending row; the advocate appears once that check passes.
 *
 * The dialog says so before and after submitting, so nobody closes it
 * expecting the roster to have changed.
 */

import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { CheckCircle2, Loader2, UserRoundPlus } from 'lucide-react';

import { FormSelectField, FormTextField } from '~/components/form-fields';
import { Button } from '~/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '~/components/ui/dialog';
import { Form } from '~/components/ui/form';
import type { SelectOption } from '~/components/ui/async-select';
import {
  usePracticeAreasQuery,
  useRequestRosterAdvocateMutation,
} from '~/features/marketplace';
import {
  rosterRequestSchema,
  type RosterRequestInput,
} from '~/lib/schema/marketplace.schema';
import { toastUtils } from '~/lib/utils/toast';

const EMPTY: RosterRequestInput = {
  full_name: '',
  practising_number: '',
  practice_areas: [],
  focus: '',
};

export function RosterRequestDialog({
  firmId,
  disabled,
}: Readonly<{ firmId: string; disabled?: boolean }>) {
  const [open, setOpen] = useState(false);
  const [sent, setSent] = useState(false);

  const { data: practiceAreas } = usePracticeAreasQuery();
  const request = useRequestRosterAdvocateMutation(firmId);

  const options: SelectOption[] = (practiceAreas ?? []).map((area) => ({
    label: area.name,
    value: area.slug,
  }));

  const form = useForm<RosterRequestInput>({
    resolver: zodResolver(rosterRequestSchema),
    defaultValues: EMPTY,
  });

  const close = (next: boolean) => {
    setOpen(next);
    if (!next) {
      // Reset on close rather than on open: a submission that failed keeps
      // what was typed if the dialog is reopened straight away.
      form.reset(EMPTY);
      setSent(false);
    }
  };

  const onSubmit = form.handleSubmit(async (values) => {
    try {
      await request.mutateAsync(values);
      setSent(true);
    } catch (error) {
      toastUtils.error(
        'That advocate was not submitted',
        error instanceof Error ? error.message : undefined
      );
    }
  });

  return (
    <Dialog open={open} onOpenChange={close}>
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={disabled}
        onClick={() => setOpen(true)}
      >
        <UserRoundPlus className="mr-1.5 h-4 w-4" aria-hidden />
        Add advocate
      </Button>

      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
        {sent ? (
          <div className="py-4 text-center">
            <CheckCircle2
              className="mx-auto h-10 w-10 text-emerald-600"
              aria-hidden
            />
            <DialogTitle className="mt-4 text-lg">Sent for review</DialogTitle>
            <DialogDescription className="mt-2">
              An administrator will check the practising number against the Law
              Society of Kenya roll. The advocate appears on your firm&apos;s
              page once that passes, and you will be told either way.
            </DialogDescription>
            <DialogFooter className="mt-6 sm:justify-center">
              <Button variant="outline" onClick={() => close(false)}>
                Close
              </Button>
              <Button
                onClick={() => {
                  form.reset(EMPTY);
                  setSent(false);
                }}
              >
                Add another
              </Button>
            </DialogFooter>
          </div>
        ) : (
          <Form {...form}>
            <form onSubmit={onSubmit} noValidate>
              <DialogHeader>
                <DialogTitle>Add an advocate to your firm</DialogTitle>
                <DialogDescription>
                  We verify every practising number before anyone is listed, so
                  this goes to an administrator first. Nothing changes on your
                  firm&apos;s page until it is approved.
                </DialogDescription>
              </DialogHeader>

              <div className="mt-5 space-y-4">
                <FormTextField
                  control={form.control}
                  name="full_name"
                  label="Full name"
                  placeholder="As registered with the LSK"
                  disabled={request.isPending}
                  required
                />
                <FormTextField
                  control={form.control}
                  name="practising_number"
                  label="Practising number"
                  placeholder="e.g. LSK/2018/07711"
                  disabled={request.isPending}
                  required
                />
                <FormSelectField
                  control={form.control}
                  name="practice_areas"
                  label="Areas of practice"
                  placeholder="Select areas"
                  options={options}
                  disabled={request.isPending}
                  multiple
                  required
                />
                <FormTextField
                  control={form.control}
                  name="focus"
                  label="Speciality or focus"
                  placeholder="Optional — e.g. Land and conveyancing"
                  disabled={request.isPending}
                />
              </div>

              <DialogFooter className="mt-6">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => close(false)}
                  disabled={request.isPending}
                >
                  Cancel
                </Button>
                <Button type="submit" disabled={request.isPending}>
                  {request.isPending ? (
                    <>
                      <Loader2
                        className="mr-2 h-4 w-4 animate-spin"
                        aria-hidden
                      />
                      Sending…
                    </>
                  ) : (
                    'Send for review'
                  )}
                </Button>
              </DialogFooter>
            </form>
          </Form>
        )}
      </DialogContent>
    </Dialog>
  );
}
