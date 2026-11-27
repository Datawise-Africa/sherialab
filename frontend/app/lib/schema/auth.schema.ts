import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';

/**
 * Auth schemas and inferred types.
 */

/**
 * POST /auth/login/ returns only identity + flags.
 * GET /auth/profile/ returns the same identity plus an optional `profile`
 * subobject with display names. Users who registered without filling a
 * profile may have `profile: null` or missing name fields.
 */
export const userProfileSchema = z.object({
  first_name: z.string().nullish(),
  last_name: z.string().nullish(),
  updated_at: z.string().nullish(),
});

export type UserProfile = z.infer<typeof userProfileSchema>;

/**
 * What the account joined as. The backend promotes this field when a
 * professional profile is created (`client` → `lawyer` / `firm_admin`); it is
 * never chosen at sign-up, so treat it as read-only here too.
 */
export const accountTypeSchema = z.enum(['client', 'lawyer', 'firm_admin']);

export type AccountType = z.infer<typeof accountTypeSchema>;

export const userSchema = z.object({
  id: z.string(),
  email: z.string().email(),
  // Older sessions were persisted before the field existed, so a stored user
  // can legitimately arrive without it — callers fall back to `client`.
  account_type: accountTypeSchema.nullish(),
  is_verified: z.boolean().optional(),
  is_active: z.boolean().optional(),
  is_superuser: z.boolean().optional(),
  profile: userProfileSchema.nullish(),
  first_name: z.string().nullish(),
  last_name: z.string().nullish(),
});

export type User = z.infer<typeof userSchema>;

export type RawUser = {
  id: string | number;
  email: string;
  account_type?: AccountType | null;
  is_verified?: boolean;
  is_active?: boolean;
  is_superuser?: boolean;
  first_name?: string;
  last_name?: string;
  profile?: {
    first_name?: string;
    last_name?: string;
  };
};

export type UserPayload = RawUser | { user: RawUser };

export const normalizeUser = (payload: UserPayload): User => {
  const raw = 'user' in payload ? payload.user : payload;
  return {
    id: String(raw.id),
    email: raw.email,
    account_type: raw.account_type ?? 'client',
    is_verified: raw.is_verified,
    is_active: raw.is_active,
    is_superuser: raw.is_superuser,
    first_name: raw.profile?.first_name ?? raw.first_name ?? '',
    last_name: raw.profile?.last_name ?? raw.last_name ?? '',
  };
};

export const authResponseSchema = z.object({
  access: z.string(),
  refresh: z.string(),
  user: userSchema,
});

export type AuthResponse = z.infer<typeof authResponseSchema>;

export type RawAuthResponse = {
  access: string;
  refresh: string;
  user: RawUser;
};

export const refreshTokenResponseSchema = z.object({
  access: z.string(),
  refresh: z.string(),
});

export type RefreshTokenResponse = z.infer<typeof refreshTokenResponseSchema>;

export const loginCredentialsSchema = z.object({
  email: z.string().email(),
  password: z.string(),
});

export type LoginCredentials = z.infer<typeof loginCredentialsSchema>;

export const registerDataSchema = z.object({
  email: z.string().email(),
  password: z.string(),
  firstName: z.string(),
  lastName: z.string(),
});

export type RegisterData = z.infer<typeof registerDataSchema>;

export const forgotPasswordDataSchema = z.object({
  email: z.string().email(),
});

export type ForgotPasswordData = z.infer<typeof forgotPasswordDataSchema>;

export const resetPasswordDataSchema = z.object({
  email: z.string().email(),
  otp_code: z.string().min(4).max(6),
  new_password: z.string().min(6),
});

export type ResetPasswordData = z.infer<typeof resetPasswordDataSchema>;

export const verifyEmailDataSchema = z.object({
  email: z.string().email(),
  otp_code: z.string().min(4).max(6),
});

export type VerifyEmailData = z.infer<typeof verifyEmailDataSchema>;

export const resendVerificationDataSchema = z.object({
  email: z.string().email(),
});

export type ResendVerificationData = z.infer<
  typeof resendVerificationDataSchema
>;

export type RegisterResponse = {
  detail: string;
  email: string;
  requires_verification: boolean;
};

export const profileUpdateDataSchema = z.object({
  first_name: z.string(),
  last_name: z.string(),
});

export type ProfileUpdateData = z.infer<typeof profileUpdateDataSchema>;

export const changeEmailDataSchema = z.object({
  new_email: z.string().email(),
  password: z.string().min(1),
});

export type ChangeEmailData = z.infer<typeof changeEmailDataSchema>;

export const changePasswordDataSchema = z.object({
  old_password: z.string(),
  new_password: z.string(),
  confirm_password: z.string(),
});

export type ChangePasswordData = z.infer<typeof changePasswordDataSchema>;

/* ────────────────────────────────────────────────────────────────────────────
 * Form schemas.
 *
 * Separate from the wire schemas above on purpose. Those describe what the API
 * accepts; these describe what a person may type, and they carry the sentences
 * shown under the field. A form schema can be stricter (a new password has
 * rules) or looser (signing in only needs *a* password — deciding whether it is
 * long enough is the server's job, and rejecting an old short password at the
 * login form would lock people out of their own accounts).
 * ──────────────────────────────────────────────────────────────────────────── */

/* Each form below keeps its schema, its inferred type and its resolver
 * together: one import per form, and nothing to keep in sync by hand. */

const emailField = z
  .string()
  .min(1, 'Enter your email address.')
  .email('That does not look like an email address.');

/** Rules for a password being *set*, never for one being *entered*. */
const newPasswordField = z
  .string()
  .min(8, 'Use at least 8 characters.')
  .regex(/[a-zA-Z]/, 'Include at least one letter.')
  .regex(/\d/, 'Include at least one number.');

const otpField = z
  .string()
  .min(1, 'Enter the code we emailed you.')
  .regex(/^\d{6}$/, 'The code is 6 digits.');

export const loginFormSchema = z.object({
  email: emailField,
  password: z.string().min(1, 'Enter your password.'),
});

export type LoginFormValues = z.infer<typeof loginFormSchema>;

export const loginResolver = zodResolver(loginFormSchema);

export const registerFormSchema = z
  .object({
    firstName: z.string().trim().min(1, 'Enter your first name.'),
    lastName: z.string().trim().min(1, 'Enter your last name.'),
    email: emailField,
    password: newPasswordField,
    confirmPassword: z.string().min(1, 'Confirm your password.'),
  })
  .refine((values) => values.password === values.confirmPassword, {
    // Reported on the field the person can fix, not on the pair.
    path: ['confirmPassword'],
    message: 'Both passwords must match.',
  });

export type RegisterFormValues = z.infer<typeof registerFormSchema>;

export const registerResolver = zodResolver(registerFormSchema);

export const forgotPasswordFormSchema = z.object({
  email: emailField,
});

export type ForgotPasswordFormValues = z.infer<typeof forgotPasswordFormSchema>;

export const forgotPasswordResolver = zodResolver(forgotPasswordFormSchema);

export const resetPasswordFormSchema = z
  .object({
    otp: otpField,
    password: newPasswordField,
    confirmPassword: z.string().min(1, 'Confirm your password.'),
  })
  .refine((values) => values.password === values.confirmPassword, {
    path: ['confirmPassword'],
    message: 'Both passwords must match.',
  });

export type ResetPasswordFormValues = z.infer<typeof resetPasswordFormSchema>;

export const resetPasswordResolver = zodResolver(resetPasswordFormSchema);

export const verifyEmailFormSchema = z.object({
  email: emailField,
  otp: otpField,
});

export type VerifyEmailFormValues = z.infer<typeof verifyEmailFormSchema>;

export const verifyEmailResolver = zodResolver(verifyEmailFormSchema);

export const setPasswordFormSchema = z
  .object({
    password: newPasswordField,
    confirmPassword: z.string().min(1, 'Confirm your password.'),
  })
  .refine((values) => values.password === values.confirmPassword, {
    path: ['confirmPassword'],
    message: 'Both passwords must match.',
  });

export type SetPasswordFormValues = z.infer<typeof setPasswordFormSchema>;

export const setPasswordResolver = zodResolver(setPasswordFormSchema);
