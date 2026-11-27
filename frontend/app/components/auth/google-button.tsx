/**
 * GoogleSignInButton — placeholder UI only.
 *
 * Renders a disabled "Continue with Google" button so the surface for the
 * future OAuth flow is visible. Clicking is a no-op; the button is marked
 * disabled and aria-disabled, and shows a "Coming soon" hint on hover.
 */
import type { ButtonHTMLAttributes } from 'react';

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  label?: string;
};

export function GoogleSignInButton({
  label = 'Continue with Google',
  className = '',
  ...rest
}: Props) {
  return (
    <button
      type="button"
      disabled
      aria-disabled="true"
      title="Coming soon"
      className={
        'group relative w-full inline-flex items-center justify-center gap-3 ' +
        'rounded-xl border border-brand-800/15 bg-white px-4 py-3 ' +
        'text-sm font-medium text-brand-950/70 shadow-sm ' +
        'cursor-not-allowed opacity-70 ' +
        'transition-all duration-200 ' +
        className
      }
      {...rest}
    >
      <GoogleGlyph className="h-5 w-5" />
      <span>{label}</span>
      <span className="ml-2 rounded-full bg-brand-100/70 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-brand-700">
        Soon
      </span>
    </button>
  );
}

function GoogleGlyph({ className = '' }: { className?: string }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <path
        d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.76h3.55c2.08-1.92 3.29-4.74 3.29-8.09z"
        fill="#4285F4"
      />
      <path
        d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.55-2.76c-.98.66-2.24 1.06-3.73 1.06-2.87 0-5.3-1.94-6.16-4.54H2.18v2.85A11 11 0 0 0 12 23z"
        fill="#34A853"
      />
      <path
        d="M5.84 14.1A6.6 6.6 0 0 1 5.5 12c0-.73.13-1.44.34-2.1V7.05H2.18A11 11 0 0 0 1 12c0 1.78.43 3.46 1.18 4.95l3.66-2.85z"
        fill="#FBBC05"
      />
      <path
        d="M12 5.38c1.62 0 3.07.56 4.21 1.65l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.05l3.66 2.85C6.7 7.31 9.13 5.38 12 5.38z"
        fill="#EA4335"
      />
    </svg>
  );
}
