import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { href, useNavigate } from 'react-router';
import { AlertCircle, ArrowLeft, Loader2 } from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Alert, AlertDescription } from '~/components/ui/alert';
import {
  useAccountRole,
  useForgotPassword,
  useResetPassword,
} from '~/features/auth';
import { AuthLayout } from '~/components/auth/auth-layout';
import { Form } from '~/components/ui/form';
import { FormPasswordField, FormTextField } from '~/components/form-fields';
import {
  forgotPasswordResolver,
  resetPasswordResolver,
} from '~/lib/schema/auth.schema';
import { generateSEOTags } from '~/lib/utils/seo';
import { redirectIfSignedIn } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'Reset Password',
    description: 'Reset your Sheria Lab account password.',
  });
}

type Step = 'email' | 'otp' | 'done';

export default function ForgotPassword() {
  const navigate = useNavigate();
  const [step, setStep] = useState<Step>('email');
  const [signedIn, setSignedIn] = useState(false);

  const [email, setEmail] = useState('');
  const [error, setError] = useState<string | null>(null);

  const forgotMutation = useForgotPassword();
  const resetMutation = useResetPassword();
  const { dashboardPath } = useAccountRole();

  // Two schemas because it is two forms wearing one page: asking for a code
  // needs an address, using the code needs the code and a password. Keeping
  // them apart is what lets step one validate without step two's rules firing
  // on empty fields.
  const emailForm = useForm({
    resolver: forgotPasswordResolver,
    mode: 'onTouched',
    defaultValues: { email: '' },
  });

  const resetForm = useForm({
    resolver: resetPasswordResolver,
    mode: 'onTouched',
    defaultValues: { otp: '', password: '', confirmPassword: '' },
  });

  const handleRequestCode = emailForm.handleSubmit(async (values) => {
    setError(null);

    try {
      await forgotMutation.mutateAsync(values);
      setEmail(values.email);
      setStep('otp');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send code.');
    }
  });

  const handleResetPassword = resetForm.handleSubmit(async (values) => {
    setError(null);

    try {
      const session = await resetMutation.mutateAsync({
        email,
        otp_code: values.otp,
        new_password: values.password,
      });
      setSignedIn(Boolean(session?.user));
      setStep('done');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reset failed.');
    }
  });

  const handleResend = async () => {
    setError(null);
    try {
      await forgotMutation.mutateAsync({ email });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not resend.');
    }
  };

  if (step === 'done') {
    // Reset returns a session — the emailed code proved the mailbox, which is
    // the same proof login asks for. Only a response without tokens still
    // sends them to sign in.
    return (
      <AuthLayout
        title="Password updated"
        subtitle={
          signedIn
            ? 'You are signed in with your new password.'
            : 'You can now sign in with your new password.'
        }
        showProfessionalRoute={false}
      >
        <Button
          onClick={() => navigate(signedIn ? dashboardPath : href('/login'))}
          className="w-full bg-brand-600 py-6 text-base font-medium text-white shadow-lg shadow-brand-900/15 hover:bg-brand-500"
        >
          {signedIn ? 'Continue' : 'Sign in'}
        </Button>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title={step === 'email' ? 'Forgot your password?' : 'Reset your password'}
      subtitle={
        step === 'email'
          ? "Enter your email and we'll send you a code."
          : `Enter the code we sent to ${email}, then choose a new password.`
      }
      showProfessionalRoute={false}
    >
      {error && (
        <Alert className="mb-4 bg-red-50 border border-red-200 text-red-700 rounded-xl">
          <AlertCircle className="h-4 w-4 text-red-500" />
          <AlertDescription className="text-sm">{error}</AlertDescription>
        </Alert>
      )}

      {/* `key` per step: the two steps render an input in the same slot, so
          without it React reconciles them into one DOM node and the email
          typed in step one turns up inside the code field in step two, while
          the form state still reads empty. */}
      {step === 'email' ? (
        <Form key="request-code" {...emailForm}>
          <form onSubmit={handleRequestCode} className="space-y-5">
            <FormTextField
              control={emailForm.control}
              name="email"
              type="email"
              label="Email address"
              placeholder="you@example.com"
              autoComplete="email"
              disabled={forgotMutation.isPending}
            />

            <Button
              type="submit"
              className="w-full bg-brand-600 hover:bg-brand-500 text-white font-medium py-6 text-base rounded-xl shadow-lg shadow-brand-900/15 group"
              disabled={forgotMutation.isPending}
            >
              {forgotMutation.isPending ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  Sending code...
                </>
              ) : (
                <>
                  Send Reset Code
                  <span className="ml-2 transition-transform duration-300 group-hover:translate-x-1">
                    →
                  </span>
                </>
              )}
            </Button>
          </form>
        </Form>
      ) : (
        <Form key="reset-password" {...resetForm}>
          <form onSubmit={handleResetPassword} className="space-y-5">
            <FormTextField
              control={resetForm.control}
              name="otp"
              label="6-digit code"
              placeholder="000000"
              autoComplete="one-time-code"
              inputMode="numeric"
              autoFocus
              className="text-center font-mono text-lg tracking-[0.5em]"
              disabled={resetMutation.isPending}
            />

            <FormPasswordField
              control={resetForm.control}
              name="password"
              label="New password"
              placeholder="••••••••"
              autoComplete="new-password"
              disabled={resetMutation.isPending}
            />

            <FormPasswordField
              control={resetForm.control}
              name="confirmPassword"
              label="Confirm new password"
              placeholder="••••••••"
              autoComplete="new-password"
              disabled={resetMutation.isPending}
            />

            <Button
              type="submit"
              className="w-full bg-brand-600 hover:bg-brand-500 text-white font-medium py-6 text-base rounded-xl shadow-lg shadow-brand-900/15"
              disabled={resetMutation.isPending}
            >
              {resetMutation.isPending ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  Resetting...
                </>
              ) : (
                'Reset Password'
              )}
            </Button>

            <div className="text-center text-sm text-brand-900/65">
              Didn&apos;t get the code?{' '}
              <button
                type="button"
                onClick={handleResend}
                disabled={forgotMutation.isPending}
                className="text-brand-700 font-medium hover:text-brand-800 underline underline-offset-2 decoration-brand-600/30 hover:decoration-brand-600/60 disabled:opacity-40"
              >
                {forgotMutation.isPending ? 'Sending...' : 'Resend'}
              </button>
            </div>
          </form>
        </Form>
      )}

      <div className="mt-6 text-center">
        <Button
          variant="ghost"
          onClick={() => navigate(href('/login'))}
          className="text-brand-900/70 hover:bg-brand-600/5 hover:text-brand-700"
        >
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back to sign in
        </Button>
      </div>
    </AuthLayout>
  );
}

/**
 * A signed-in visitor never sees this form; they are sent where the login
 * redirect would have taken them (A6).
 */
export const middleware = [redirectIfSignedIn];
