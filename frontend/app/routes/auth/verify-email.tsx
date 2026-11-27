import { useEffect, useRef, useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, useNavigate, useSearchParams } from 'react-router';
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle,
  Loader2,
  Shield,
} from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Alert, AlertDescription } from '~/components/ui/alert';
import {
  useAccountRole,
  useResendVerification,
  useVerifyEmail,
} from '~/features/auth';
import { AuthLayout } from '~/components/auth/auth-layout';
import { Form } from '~/components/ui/form';
import { FormTextField } from '~/components/form-fields';
import { verifyEmailResolver } from '~/lib/schema/auth.schema';
import { generateSEOTags } from '~/lib/utils/seo';
import { appendReturnTo, sanitizeReturnTo } from '~/lib/utils/safe-return';

export function meta() {
  return generateSEOTags({
    title: 'Verify Email',
    description: 'Confirm your email to activate your Sheria Lab account.',
  });
}

const RESEND_COOLDOWN_SECONDS = 30;

/**
 * Mirrors `OTP_EXPIRY_MINUTES` on the API (15 by default).
 *
 * Only counted down for a code *this screen* sent: a code that arrived by
 * email minutes ago has an issue time we do not know, and a timer started on
 * page load would be a confident wrong number (A7).
 */
const OTP_EXPIRY_SECONDS = 15 * 60;

const formatCountdown = (seconds: number) =>
  `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;

export default function VerifyEmail() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const emailFromQuery = searchParams.get('email') ?? '';
  // Preserve "send me back where I was" through the verification step.
  const loginHref = appendReturnTo('/login', searchParams.get('returnTo'));

  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [verified, setVerified] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [expiresIn, setExpiresIn] = useState<number | null>(null);
  const cooldownTimer = useRef<ReturnType<typeof setInterval> | null>(null);

  const verifyMutation = useVerifyEmail();
  const { dashboardPath } = useAccountRole();
  const resendMutation = useResendVerification();

  useEffect(() => {
    return () => {
      if (cooldownTimer.current) clearInterval(cooldownTimer.current);
    };
  }, []);

  // Ticks only while we know when the code was issued.
  useEffect(() => {
    if (expiresIn === null || expiresIn <= 0) return;
    const timer = setInterval(
      () => setExpiresIn((s) => (s === null ? null : Math.max(0, s - 1))),
      1000
    );
    return () => clearInterval(timer);
  }, [expiresIn]);

  const startCooldown = () => {
    setResendCooldown(RESEND_COOLDOWN_SECONDS);
    if (cooldownTimer.current) clearInterval(cooldownTimer.current);
    cooldownTimer.current = setInterval(() => {
      setResendCooldown((s) => {
        if (s <= 1 && cooldownTimer.current) {
          clearInterval(cooldownTimer.current);
          cooldownTimer.current = null;
        }
        return Math.max(0, s - 1);
      });
    }, 1000);
  };

  // The schema owns the rules now: the old guard let a 4- or 5-digit code
  // through to the API even though the screen asked for six, so a mistyped
  // code came back as a generic server failure instead of a field message.
  const form = useForm({
    resolver: verifyEmailResolver,
    mode: 'onTouched',
    defaultValues: { email: emailFromQuery, otp: '' },
  });

  const email = form.watch('email');
  // Only after they say the address is wrong; the arriving-from-registration
  // case is the common one and it should not invite editing.
  const [editingEmail, setEditingEmail] = useState(false);

  const handleVerify = form.handleSubmit(async (values) => {
    setError(null);
    setSuccessMessage(null);

    try {
      const session = await verifyMutation.mutateAsync({
        email: values.email,
        otp_code: values.otp,
      });
      setVerified(true);
      // Verification now returns a session, so this lands in the app rather
      // than at a login form asking for the password typed a minute ago. An
      // already-verified account gets no tokens back — that one still goes to
      // sign in, because there is nothing to sign them in with.
      const destination = session?.user
        ? (sanitizeReturnTo(searchParams.get('returnTo')) ?? dashboardPath)
        : loginHref;
      setTimeout(() => navigate(destination, { replace: true }), 1200);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification failed.');
    }
  });

  const handleResend = async () => {
    setError(null);
    setSuccessMessage(null);

    if (!email) {
      setError('Enter your email first.');
      return;
    }

    try {
      await resendMutation.mutateAsync({ email });
      setSuccessMessage(
        'If an unverified account exists, a new code has been sent.'
      );
      startCooldown();
      setExpiresIn(OTP_EXPIRY_SECONDS);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Could not resend the code.'
      );
    }
  };

  if (verified) {
    return (
      <AuthLayout
        title="Email verified"
        subtitle="Taking you to sign in…"
        showProfessionalRoute={false}
      >
        <div className="flex justify-center">
          <CheckCircle className="h-12 w-12 text-brand-600" aria-hidden />
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title="Verify your email"
      subtitle="Enter the 6-digit code we just sent to your inbox."
      showProfessionalRoute={false}
    >
      <Form {...form}>
        <form onSubmit={handleVerify} className="space-y-6">
          {error && (
            <Alert className="bg-red-50 border border-red-200 text-red-700 rounded-xl">
              <AlertCircle className="h-4 w-4 text-red-500" />
              <AlertDescription className="text-sm">{error}</AlertDescription>
            </Alert>
          )}
          {successMessage && (
            <Alert className="bg-brand-50 border border-brand-200 text-brand-800 rounded-xl">
              <CheckCircle className="h-4 w-4 text-brand-600" />
              <AlertDescription className="text-sm">
                {successMessage}
              </AlertDescription>
            </Alert>
          )}

          {/* The code was emailed to one address. Leaving that address freely
              editable means a stray keystroke guarantees a mismatch, and the
              failure reads as a bad code rather than a changed address — so it
              is display-only, with a way out for someone who mistyped it at
              registration. */}
          {emailFromQuery && !editingEmail ? (
            <div className="space-y-1.5">
              <p className="text-sm font-medium text-brand-900">
                Email address
              </p>
              <div className="flex items-center justify-between gap-3 rounded-xl border border-brand-800/10 bg-brand-50/50 px-3 py-2.5">
                <span className="truncate text-sm text-brand-950">
                  {emailFromQuery}
                </span>
                <button
                  type="button"
                  onClick={() => setEditingEmail(true)}
                  className="shrink-0 text-xs font-medium text-brand-700 underline underline-offset-2 hover:text-brand-900"
                >
                  Wrong address?
                </button>
              </div>
            </div>
          ) : (
            <FormTextField
              control={form.control}
              name="email"
              type="email"
              label="Email address"
              placeholder="you@example.com"
              autoComplete="email"
              disabled={verifyMutation.isPending}
            />
          )}

          <FormTextField
            control={form.control}
            name="otp"
            label="Verification code"
            placeholder="000000"
            autoComplete="one-time-code"
            inputMode="numeric"
            // The code is the only thing this screen asks for, and it was not
            // focused on load. Wide tracking in a monospace face so a pasted
            // code can be read digit by digit without splitting the field into
            // six inputs (A5).
            autoFocus
            className="text-center font-mono text-lg tracking-[0.5em]"
            disabled={verifyMutation.isPending}
          />

          <div className="flex items-center gap-2 text-xs text-brand-900/65 bg-brand-50/50 p-3 rounded-xl border border-brand-800/5">
            <Shield className="h-3 w-3 flex-shrink-0 text-brand-700/60" />
            <span aria-live="polite">
              {expiresIn === null
                ? 'Each code expires 15 minutes after it is sent'
                : expiresIn > 0
                  ? `This code expires in ${formatCountdown(expiresIn)}`
                  : 'This code has expired — send yourself a new one'}
            </span>
          </div>

          <Button
            type="submit"
            className="w-full bg-brand-600 hover:bg-brand-500 text-white font-medium py-6 text-base rounded-xl shadow-lg shadow-brand-900/15 transition-all duration-300 hover:scale-[1.01] active:scale-[0.99]"
            disabled={verifyMutation.isPending}
          >
            {verifyMutation.isPending ? (
              <>
                <Loader2 className="h-5 w-5 mr-2 animate-spin" />
                Verifying...
              </>
            ) : (
              'Verify Email'
            )}
          </Button>

          <div className="text-center text-sm text-brand-900/65">
            Didn&apos;t receive the code?{' '}
            <button
              type="button"
              onClick={handleResend}
              disabled={resendMutation.isPending || resendCooldown > 0}
              className="text-brand-700 font-medium hover:text-brand-800 transition-colors duration-300 disabled:text-brand-900/30 disabled:cursor-not-allowed underline underline-offset-2 decoration-brand-600/30 hover:decoration-brand-600/60"
            >
              {resendMutation.isPending
                ? 'Sending...'
                : resendCooldown > 0
                  ? `Resend in ${resendCooldown}s`
                  : 'Resend code'}
            </button>
          </div>
        </form>
      </Form>

      <div className="mt-6 border-t border-brand-900/10 pt-6 text-center">
        <Link
          to={loginHref}
          className="inline-flex items-center text-sm text-brand-900/70 transition-colors hover:text-brand-700"
        >
          <ArrowLeft className="mr-1 h-4 w-4" />
          Back to sign in
        </Link>
      </div>
    </AuthLayout>
  );
}
