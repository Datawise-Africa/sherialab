import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { href, Link, useNavigate, useSearchParams } from 'react-router';
import { AlertCircle, Loader2 } from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Form } from '~/components/ui/form';
import { FormPasswordField, FormTextField } from '~/components/form-fields';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { loginResolver } from '~/lib/schema/auth.schema';
import { EmailNotVerifiedError, useLoginMutation } from '~/features/auth';
import { appendReturnTo, sanitizeReturnTo } from '~/lib/utils/safe-return';
import { AuthLayout } from '~/components/auth/auth-layout';
import { GoogleSignInButton } from '~/components/auth/google-button';
import { generateSEOTags } from '~/lib/utils/seo';
import { redirectIfSignedIn } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'Sign In',
    description:
      'Sign in to your Sheria Lab account to access Kenyan legal research tools.',
  });
}

export default function Login() {
  const [localError, setLocalError] = useState('');
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const loginMutation = useLoginMutation();

  // `onTouched` rather than `onSubmit`: a typo in the email should be called
  // out when the person leaves the field, not after a round trip that comes
  // back as a generic failure. It is not `onChange` either — flagging
  // "not an email address" on the third keystroke is nagging, not feedback.
  const form = useForm({
    resolver: loginResolver,
    mode: 'onTouched',
    defaultValues: { email: '', password: '' },
  });

  const onSubmit = form.handleSubmit(async (values) => {
    setLocalError('');

    try {
      const data = await loginMutation.mutateAsync(values);
      // Return the user to where they were (e.g. their search/filters or chat)
      // when present; otherwise the usual landing page.
      const returnTo = sanitizeReturnTo(searchParams.get('returnTo'));
      // Land people where their account actually lives. A professional sent
      // to '/' has to discover the dashboard on their own, which for an
      // advocate who just got approved reads as "nothing happened". The login
      // response already carries account_type, so no extra request is needed;
      // '/dashboard' then forwards to the lawyer or firm view.
      const home = data.user?.is_superuser
        ? '/admin/dashboard'
        : data.user?.account_type !== 'client'
          ? '/dashboard'
          : '/';
      navigate(returnTo ?? home);
    } catch (err) {
      if (err instanceof EmailNotVerifiedError) {
        navigate(
          appendReturnTo(
            `/verify-email?email=${encodeURIComponent(err.email)}`,
            searchParams.get('returnTo')
          )
        );
        return;
      }
      const error = err as Error;
      setLocalError(error.message || 'Failed to login. Please try again.');
    }
  });

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Sign in to continue to Sheria Lab"
    >
      <GoogleSignInButton />

      <div className="my-6 flex items-center gap-3">
        <span className="h-px flex-1 bg-brand-900/10" />
        <span className="text-[11px] font-medium uppercase tracking-wider text-brand-900/65">
          or sign in with email
        </span>
        <span className="h-px flex-1 bg-brand-900/10" />
      </div>

      <Form {...form}>
        <form onSubmit={onSubmit} className="space-y-6">
          {localError && (
            <Alert className="border-red-200 bg-red-50 text-red-700">
              <AlertCircle className="h-4 w-4 text-red-500" />
              <AlertDescription>{localError}</AlertDescription>
            </Alert>
          )}

          <FormTextField
            control={form.control}
            name="email"
            type="email"
            label="Email Address"
            placeholder="you@example.com"
            autoComplete="email"
            disabled={loginMutation.isPending}
          />

          <div className="space-y-1">
            <FormPasswordField
              control={form.control}
              name="password"
              label="Password"
              placeholder="••••••••"
              autoComplete="current-password"
              disabled={loginMutation.isPending}
            />
            <div className="flex justify-end">
              <Link
                to={href('/forgot-password')}
                className="text-xs text-brand-700 underline-offset-2 decoration-brand-600/30 hover:text-brand-800 hover:underline"
              >
                Forgot password?
              </Link>
            </div>
          </div>

          <Button
            type="submit"
            className="w-full bg-brand-600 py-6 text-lg font-semibold text-white shadow-lg shadow-brand-900/15 hover:bg-brand-500"
            disabled={loginMutation.isPending}
          >
            {loginMutation.isPending ? (
              <>
                <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                Signing in...
              </>
            ) : (
              'Sign In'
            )}
          </Button>
        </form>
      </Form>

      <p className="mt-6 text-center text-sm text-brand-900/70">
        No account?{' '}
        <Link
          to={appendReturnTo(href('/register'), searchParams.get('returnTo'))}
          className="font-semibold text-brand-700 hover:underline"
        >
          Sign up
        </Link>
      </p>
    </AuthLayout>
  );
}

/**
 * A signed-in visitor never sees this form; they are sent where the login
 * redirect would have taken them (A6).
 */
export const middleware = [redirectIfSignedIn];
