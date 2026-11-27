/**
 * `/marketplace/activate/:uid/:token` — the last step of applying.
 *
 * An approved professional arrives here from their approval email and chooses
 * a password. No password is ever generated or emailed: the link carries a
 * single-use token that stops working the moment a password is set, so there
 * is never a working credential sitting in an inbox.
 *
 * Standalone, outside the app shell. The recipient has no session yet and the
 * marketing nav would be noise around the one thing they came to do.
 */

import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { useNavigate, useParams } from 'react-router';
import { CheckCircle2, Loader2, TriangleAlert } from 'lucide-react';

import { FormPasswordField } from '~/components/form-fields';
import { PasswordChecks } from '~/components/auth/password-checks';
import { AuthLayout } from '~/components/auth/auth-layout';
import { Button } from '~/components/ui/button';
import { Form } from '~/components/ui/form';
import { useAccountRole } from '~/features/auth';
import { useActivateAccountMutation } from '~/features/marketplace/applications';
import { getApiErrorMessage } from '~/lib/api/errors';
import {
  activateAccountSchema,
  type ActivateAccountInput,
} from '~/lib/schema/marketplace.schema';
import { generateSEOTags } from '~/lib/utils/seo';

export function meta() {
  return generateSEOTags({
    title: 'Set your password',
    description:
      'Set a password to open your Sheria Lab marketplace dashboard.',
    url: '/marketplace/activate',
    noIndex: true,
  });
}

export default function ActivateAccountPage() {
  const { uid, token } = useParams();
  const navigate = useNavigate();
  const activate = useActivateAccountMutation();
  const { dashboardPath } = useAccountRole();
  const [email, setEmail] = useState<string | null>(null);
  const [signedIn, setSignedIn] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  const form = useForm<ActivateAccountInput>({
    resolver: zodResolver(activateAccountSchema),
    defaultValues: { password: '', confirm_password: '' },
  });

  // Watched only to drive the rules panel; the schema still validates.
  const password = form.watch('password');

  const handleSubmit = form.handleSubmit(async (values) => {
    if (!uid || !token) {
      setFailure('This link is incomplete. Use the link from your email.');
      return;
    }
    setFailure(null);
    try {
      const result = await activate.mutateAsync({
        uid,
        token,
        password: values.password,
      });
      setEmail(result.email ?? null);
      setSignedIn(Boolean(result.user));
    } catch (error) {
      // A dead link is not a field error — it is the whole page's state, and
      // no amount of retyping a password will fix it.
      setFailure(getApiErrorMessage(error));
    }
  });

  if (email) {
    return (
      <Shell>
        <CheckCircle2
          className="mx-auto mb-4 h-12 w-12 text-emerald-600"
          aria-hidden
        />
        <h1 className="text-2xl font-bold text-brand-900">You’re all set</h1>
        {/* Activation signs them in, so this opens the dashboard instead of
            asking for the password they chose on the previous screen. A
            response without tokens still routes to sign-in. */}
        <p className="mt-3 text-brand-900/65">
          {signedIn ? (
            <>
              You are signed in as{' '}
              <span className="font-medium text-brand-900">{email}</span>. Your
              profile is already listed.
            </>
          ) : (
            <>
              Your password is saved. Sign in with{' '}
              <span className="font-medium text-brand-900">{email}</span> to
              open your dashboard — your profile is already listed.
            </>
          )}
        </p>
        <Button
          className="mt-6 w-full"
          onClick={() => navigate(signedIn ? dashboardPath : '/login')}
        >
          {signedIn ? 'Open my dashboard' : 'Sign in'}
        </Button>
      </Shell>
    );
  }

  return (
    <Shell>
      {failure ? (
        <div
          role="alert"
          className="mt-5 flex gap-2.5 rounded-lg border border-destructive/25 bg-destructive/5 p-3 text-left"
        >
          <TriangleAlert
            className="mt-0.5 h-4 w-4 shrink-0 text-destructive"
            aria-hidden
          />
          <p className="text-sm text-destructive">{failure}</p>
        </div>
      ) : null}

      <Form {...form}>
        <form onSubmit={handleSubmit} className="mt-6 space-y-4 text-left">
          <FormPasswordField
            control={form.control}
            name="password"
            label="New password"
            autoComplete="new-password"
            disabled={activate.isPending}
            required
          />
          <PasswordChecks password={password} />
          <FormPasswordField
            control={form.control}
            name="confirm_password"
            label="Confirm password"
            autoComplete="new-password"
            disabled={activate.isPending}
            required
          />
          <Button
            type="submit"
            className="w-full"
            disabled={activate.isPending}
          >
            {activate.isPending ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden />
                Saving…
              </>
            ) : (
              'Save password'
            )}
          </Button>
        </form>
      </Form>

      <p className="mt-5 text-xs text-brand-900/65">
        This link can only be used once. If it has expired, ask an administrator
        to send a new one.
      </p>
    </Shell>
  );
}

/**
 * Kept as a name so the two states below read the same, but the chrome is now
 * the shared auth layout rather than a fifth bespoke card.
 */
function Shell({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <AuthLayout
      title="Set your password"
      subtitle="Your application was approved — choose a password to open your dashboard."
      showProfessionalRoute={false}
    >
      {children}
    </AuthLayout>
  );
}
