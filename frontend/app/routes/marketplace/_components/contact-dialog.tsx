/**
 * Contact — where browsing turns into a client relationship (spec §8, §40–§47).
 *
 * Two pieces live here because they are two halves of one decision:
 *
 * - `ContactButton` handles the auth gate. Browsing is deliberately open, so
 *   sign-in is asked for *here* and nowhere earlier. An anonymous visitor is
 *   sent to login with a `returnTo` pointing back at this profile, so they
 *   land where they left off rather than on the home page.
 * - `ContactDialog` is the request form itself.
 *
 * The form validates before sending because the backend's rules (20-character
 * minimum, specialization must sit under the chosen practice area) are cheap to
 * enforce here and produce a much better message than a raw 400.
 */

import { useMemo, useState } from 'react';
import { Link, useLocation } from 'react-router';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { CheckCircle2, Loader2, MessageSquare } from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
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
import {
  FormSelectField,
  FormTextField,
  FormTextareaField,
} from '~/components/form-fields';
import { Switch } from '~/components/ui/switch';
import { Label } from '~/components/ui/label';
import {
  useCountiesQuery,
  usePracticeAreasQuery,
  useSendLegalRequestMutation,
} from '~/features/marketplace';
import { useAccountRole, useAuthStore } from '~/features/auth';
import {
  legalRequestSchema,
  stripEmptyOptionals,
  type LegalRequestInput,
} from '~/lib/schema/marketplace.schema';
import type {
  CreateLegalRequestPayload,
  ProfessionalType,
} from '~/lib/types/marketplace';
import { appendReturnTo } from '~/lib/utils/safe-return';

interface ContactTarget {
  id: string;
  type: ProfessionalType;
  name: string;
}

// ── Dialog ──────────────────────────────────────────────────────────────────

interface ContactDialogProps {
  target: ContactTarget;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function ContactDialog({
  target,
  open,
  onOpenChange,
}: Readonly<ContactDialogProps>) {
  const practiceAreasQuery = usePracticeAreasQuery(true);
  const countiesQuery = useCountiesQuery();
  const sendRequest = useSendLegalRequestMutation();

  const form = useForm<LegalRequestInput>({
    resolver: zodResolver(legalRequestSchema),
    defaultValues: {
      practice_area: '',
      specialization: '',
      title: '',
      description: '',
      county: '',
      city: '',
      remote_requested: false,
      contact_name: '',
      contact_phone: '',
    },
  });

  const selectedArea = form.watch('practice_area');

  const practiceAreaOptions = useMemo(
    () =>
      (practiceAreasQuery.data ?? []).map((area) => ({
        label: area.name,
        value: area.slug,
      })),
    [practiceAreasQuery.data]
  );

  /**
   * Specializations are scoped to the chosen area rather than fetched
   * separately — the backend rejects a pairing that doesn't match, so offering
   * the full list would be offering a guaranteed 400.
   */
  const specializationOptions = useMemo(() => {
    if (!selectedArea) return [];
    const area = (practiceAreasQuery.data ?? []).find(
      (candidate) => candidate.slug === selectedArea
    );
    return (area?.specializations ?? []).map((item) => ({
      label: item.name,
      value: item.slug,
    }));
  }, [practiceAreasQuery.data, selectedArea]);

  const countyOptions = useMemo(
    () =>
      (countiesQuery.data ?? []).map((county) => ({
        label: county.name,
        value: county.slug,
      })),
    [countiesQuery.data]
  );

  const handleOpenChange = (next: boolean) => {
    if (!next) {
      form.reset();
      sendRequest.reset();
    }
    onOpenChange(next);
  };

  const onSubmit = (values: LegalRequestInput) => {
    const payload = {
      ...stripEmptyOptionals(values),
      // The target is a discriminated pair: exactly one of these, never both.
      [target.type === 'lawyer' ? 'lawyer' : 'firm']: target.id,
      remote_requested: values.remote_requested,
    } as CreateLegalRequestPayload;

    sendRequest.mutate(payload);
  };

  const isSent = sendRequest.isSuccess;

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
        {isSent ? (
          <div className="py-4 text-center">
            <CheckCircle2
              className="mx-auto h-10 w-10 text-emerald-600"
              aria-hidden
            />
            <DialogTitle className="mt-4 text-lg">Request sent</DialogTitle>
            <DialogDescription className="mt-2">
              {target.name} has it in their inbox. You&apos;ll see their reply
              under your requests — nothing is charged for this.
            </DialogDescription>
            <DialogFooter className="mt-6 sm:justify-center">
              <Button variant="outline" onClick={() => handleOpenChange(false)}>
                Close
              </Button>
              <Button asChild>
                <Link to="/marketplace/requests">View my requests</Link>
              </Button>
            </DialogFooter>
          </div>
        ) : (
          <>
            <DialogHeader>
              <DialogTitle>Contact {target.name}</DialogTitle>
              <DialogDescription>
                Describe your matter. It is sent privately — only {target.name}{' '}
                can read it, and sending costs nothing.
              </DialogDescription>
            </DialogHeader>

            <Form {...form}>
              <form
                onSubmit={form.handleSubmit(onSubmit)}
                className="space-y-4"
                noValidate
              >
                <FormSelectField
                  control={form.control}
                  name="practice_area"
                  label="Area of law"
                  placeholder="Select the area of law"
                  options={practiceAreaOptions}
                  required
                />

                {specializationOptions.length > 0 && (
                  <FormSelectField
                    control={form.control}
                    name="specialization"
                    label="Specialization"
                    placeholder="Optional — narrow it down"
                    options={specializationOptions}
                  />
                )}

                <FormTextField
                  control={form.control}
                  name="title"
                  label="Title"
                  placeholder="e.g. Arrested at a roadblock"
                  required
                />

                <FormTextareaField
                  control={form.control}
                  name="description"
                  label="What has happened?"
                  placeholder="Explain the situation in your own words — dates, who is involved, and what you need."
                  required
                />

                <div className="grid gap-4 sm:grid-cols-2">
                  <FormSelectField
                    control={form.control}
                    name="county"
                    label="County"
                    placeholder="Optional"
                    options={countyOptions}
                  />
                  <FormTextField
                    control={form.control}
                    name="city"
                    label="Town or city"
                    placeholder="Optional"
                  />
                </div>

                <div className="flex items-center justify-between rounded-lg border border-border p-3">
                  <div className="pr-4">
                    <Label htmlFor="remote_requested" className="text-sm">
                      I&apos;m happy to meet remotely
                    </Label>
                    <p className="text-muted-foreground mt-0.5 text-xs">
                      Phone or video instead of an in-person appointment.
                    </p>
                  </div>
                  <Switch
                    id="remote_requested"
                    checked={form.watch('remote_requested')}
                    onCheckedChange={(checked) =>
                      form.setValue('remote_requested', checked)
                    }
                  />
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <FormTextField
                    control={form.control}
                    name="contact_name"
                    label="Your name"
                    placeholder="Optional"
                  />
                  <FormTextField
                    control={form.control}
                    name="contact_phone"
                    label="Phone number"
                    placeholder="Optional"
                  />
                </div>

                <p className="text-muted-foreground text-xs">
                  Your phone number is only released to {target.name} if they
                  accept the request.
                </p>

                {sendRequest.isError && (
                  <Alert variant="destructive">
                    <AlertDescription>
                      {sendRequest.error.message}
                    </AlertDescription>
                  </Alert>
                )}

                <DialogFooter>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => handleOpenChange(false)}
                  >
                    Cancel
                  </Button>
                  <Button type="submit" disabled={sendRequest.isPending}>
                    {sendRequest.isPending && (
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    )}
                    Send request
                  </Button>
                </DialogFooter>
              </form>
            </Form>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

// ── Button + auth gate ──────────────────────────────────────────────────────

interface ContactButtonProps {
  target: ContactTarget;
  className?: string;
  /**
   * The "free to contact" line is styled for the dark profile hero. On the
   * light result cards it is unreadable and collides with the tags below, so
   * those pass `caption={false}`.
   */
  caption?: boolean;
}

export function ContactButton({
  target,
  className,
  caption = true,
}: Readonly<ContactButtonProps>) {
  const [isOpen, setIsOpen] = useState(false);
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const user = useAuthStore((state) => state.user);
  const { accountType, isRoleKnown } = useAccountRole();
  const location = useLocation();

  const isSuperuser = Boolean(user?.is_superuser);
  // Withheld until the role is known rather than assumed: guessing "client"
  // would flash a Contact button at an advocate and then take it away.
  const isClient = isRoleKnown && accountType === 'client' && !isSuperuser;

  // Anonymous visitors get sent to sign in and returned to this exact profile.
  if (!isAuthenticated) {
    const returnTo = `${location.pathname}${location.search}`;
    return (
      <div>
        <Button asChild className={className}>
          <Link to={appendReturnTo('/login', returnTo)}>
            <MessageSquare className="mr-2 h-4 w-4" />
            Contact
          </Link>
        </Button>
        {caption && (
          <p className="mt-2 text-center text-xs text-brand-100/70 sm:text-right">
            Sign in to contact — free
          </p>
        )}
      </div>
    );
  }

  // A professional account cannot brief another professional, and an
  // administrator oversees the marketplace rather than buying in it. Saying so
  // is kinder than a button that opens a form the API will refuse — and than
  // one that silently is not there.
  if (!isClient) {
    return (
      <p className="text-xs text-brand-100/70 sm:text-right">
        {isSuperuser
          ? 'Administrator accounts do not send requests.'
          : 'Your account receives requests rather than sending them.'}
      </p>
    );
  }

  return (
    <div>
      <Button className={className} onClick={() => setIsOpen(true)}>
        <MessageSquare className="mr-2 h-4 w-4" />
        Contact
      </Button>
      {caption && (
        <p className="mt-2 text-center text-xs text-brand-100/70 sm:text-right">
          Free to contact
        </p>
      )}
      <ContactDialog target={target} open={isOpen} onOpenChange={setIsOpen} />
    </div>
  );
}
