import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { href, Link, useNavigate, useSearchParams } from 'react-router';
import { AlertCircle, ArrowRight, Loader2 } from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Form } from '~/components/ui/form';
import { FormPasswordField, FormTextField } from '~/components/form-fields';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { useRegisterMutation } from '~/features/auth';
import { AuthLayout } from '~/components/auth/auth-layout';
import { PasswordChecks } from '~/components/auth/password-checks';
import { GoogleSignInButton } from '~/components/auth/google-button';
import { registerResolver } from '~/lib/schema/auth.schema';
import { generateSEOTags } from '~/lib/utils/seo';
import { appendReturnTo } from '~/lib/utils/safe-return';
import { redirectIfSignedIn } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'Create Account',
    description:
      "Join Sheria Lab and access Kenya's most comprehensive legal research platform.",
  });
}

export default function Register() {
  const [localError, setLocalError] = useState('');
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const registerMutation = useRegisterMutation();

  const form = useForm({
    resolver: registerResolver,
    mode: 'onTouched',
    defaultValues: {
      firstName: '',
      lastName: '',
      email: '',
      password: '',
      confirmPassword: '',
    },
  });

  // Watched only to drive the strength meter; validation itself is the
  // schema's job, so the two cannot disagree about what a good password is.
  const password = form.watch('password');

  const onSubmit = form.handleSubmit(async (values) => {
    setLocalError('');

    try {
      await registerMutation.mutateAsync(values);
      navigate(
        appendReturnTo(
          `/verify-email?email=${encodeURIComponent(values.email)}`,
          searchParams.get('returnTo')
        )
      );
    } catch (err) {
      const error = err as Error;
      setLocalError(error.message || 'Failed to register. Please try again.');
    }
  });

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Free to start. No card, no commitment."
    >
      <GoogleSignInButton />

      <div className="my-6 flex items-center gap-3">
        <span className="h-px flex-1 bg-brand-900/10" />
        <span className="text-[11px] font-medium uppercase tracking-wider text-brand-900/65">
          or sign up with email
        </span>
        <span className="h-px flex-1 bg-brand-900/10" />
      </div>

      <Form {...form}>
        <form onSubmit={onSubmit} className="space-y-6">
          {localError && (
            <Alert className="rounded-xl border border-red-200 bg-red-50 text-red-700">
              <AlertCircle className="h-4 w-4 text-red-500" />
              <AlertDescription className="text-sm">
                {localError}
              </AlertDescription>
            </Alert>
          )}

          <div className="grid grid-cols-2 gap-4">
            <FormTextField
              control={form.control}
              name="firstName"
              autoComplete="given-name"
              label="First name"
              disabled={registerMutation.isPending}
            />
            <FormTextField
              control={form.control}
              name="lastName"
              autoComplete="family-name"
              label="Last name"
              disabled={registerMutation.isPending}
            />
          </div>

          <FormTextField
            control={form.control}
            name="email"
            autoComplete="email"
            type="email"
            label="Email address"
            placeholder="you@example.com"
            disabled={registerMutation.isPending}
          />

          <div className="space-y-2">
            <FormPasswordField
              control={form.control}
              name="password"
              autoComplete="new-password"
              label="Password"
              placeholder="••••••••"
              disabled={registerMutation.isPending}
            />

            {/* The rules, stated up front rather than discovered by being
                rejected. Shared with the activation screen (X15). */}
            <PasswordChecks password={password} />
          </div>

          <FormPasswordField
            control={form.control}
            name="confirmPassword"
            autoComplete="new-password"
            label="Confirm password"
            placeholder="••••••••"
            disabled={registerMutation.isPending}
          />

          <Button
            type="submit"
            className="group w-full rounded-xl bg-brand-600 py-6 text-base font-medium text-white shadow-lg shadow-brand-900/15 transition-all duration-300 hover:bg-brand-500"
            disabled={registerMutation.isPending}
          >
            {registerMutation.isPending ? (
              <>
                <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                Creating account...
              </>
            ) : (
              <>
                Create Account
                <ArrowRight className="ml-2 h-4 w-4 transition-transform duration-300 group-hover:translate-x-1" />
              </>
            )}
          </Button>
        </form>
      </Form>

      <p className="mt-6 text-center text-sm text-brand-900/70">
        Already have an account?{' '}
        <Link
          to={appendReturnTo(href('/login'), searchParams.get('returnTo'))}
          className="font-semibold text-brand-700 hover:underline"
        >
          Sign in
        </Link>
      </p>

      {/* Terms of Service is not written yet, and asking someone to agree to a
          document that 404s is worse than not asking. Restore the clause — and
          the `/terms` route — when the text exists. */}
      <p className="mt-6 text-center text-xs leading-relaxed text-brand-900/70">
        By creating an account you agree to our{' '}
        <Link to={href('/privacy')} className="underline underline-offset-2">
          Privacy Policy
        </Link>
        .
      </p>
    </AuthLayout>
  );
}

/**
 * A signed-in visitor never sees this form; they are sent where the login
 * redirect would have taken them (A6).
 */
export const middleware = [redirectIfSignedIn];
