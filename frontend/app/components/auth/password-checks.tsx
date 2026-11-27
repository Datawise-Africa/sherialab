/**
 * The rules for a password being set, stated while it is typed.
 *
 * Registration showed them; the marketplace activation screen — where an
 * approved advocate sets their first password — showed nothing, so the rules
 * were discovered by rejection (X15). One component now, so the two screens
 * cannot drift apart on what a good password is.
 *
 * The list mirrors `newPasswordField` in `auth.schema.ts`; the schema is still
 * what validates.
 */

import { Check } from 'lucide-react';

export function passwordChecksFor(password: string) {
  return [
    { label: 'At least 8 characters', met: password.length >= 8 },
    { label: 'A letter', met: /[a-zA-Z]/.test(password) },
    { label: 'A number', met: /\d/.test(password) },
  ];
}

export function PasswordChecks({ password }: Readonly<{ password: string }>) {
  // Nothing to measure yet — an empty field gets no verdict.
  if (!password) return null;

  const checks = passwordChecksFor(password);
  const met = checks.filter((check) => check.met).length;

  return (
    <div className="space-y-1.5 rounded-lg bg-brand-50/70 p-3">
      <div className="h-1 w-full overflow-hidden rounded-full bg-brand-900/10">
        <div
          className="h-full rounded-full bg-brand-600 transition-all duration-300"
          style={{ width: `${(met / checks.length) * 100}%` }}
        />
      </div>
      <ul className="space-y-0.5">
        {checks.map((check) => (
          <li
            key={check.label}
            className={
              check.met
                ? 'flex items-center gap-1.5 text-xs text-brand-800'
                : 'flex items-center gap-1.5 text-xs text-brand-900/65'
            }
          >
            {check.met ? (
              <Check className="h-3 w-3" aria-hidden />
            ) : (
              <span
                className="h-3 w-3 rounded-full border border-current"
                aria-hidden
              />
            )}
            {check.label}
          </li>
        ))}
      </ul>
    </div>
  );
}
