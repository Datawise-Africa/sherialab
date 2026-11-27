import { z } from 'zod';

/**
 * Marketplace form schemas.
 *
 * Validation mirrors what the backend enforces (datawise_gpt
 * `my_docs/MARKETPLACE_API.md`) so a request is rejected in the form rather
 * than by a 400 the user cannot act on. The one rule worth calling out is the
 * 20-character minimum on `description`: the backend rejects anything shorter,
 * and "help me" is exactly what a panicked client types first.
 */

export const MIN_REQUEST_DESCRIPTION = 20;

export const legalRequestSchema = z.object({
  practice_area: z.string().min(1, 'Choose the area of law this falls under.'),
  specialization: z.string().optional(),
  title: z
    .string()
    .trim()
    .min(5, 'Give the matter a short title.')
    .max(150, 'Keep the title under 150 characters.'),
  description: z
    .string()
    .trim()
    .min(
      MIN_REQUEST_DESCRIPTION,
      `Please describe the matter in at least ${MIN_REQUEST_DESCRIPTION} characters.`
    )
    .max(5000, 'Keep the description under 5000 characters.'),
  county: z.string().optional(),
  city: z.string().trim().max(120).optional(),
  remote_requested: z.boolean(),
  contact_name: z.string().trim().max(150).optional(),
  contact_phone: z
    .string()
    .trim()
    .max(32)
    .optional()
    .refine(
      (value) => !value || /^\+?[0-9\s-]{7,}$/.test(value),
      'Enter a valid phone number, e.g. +254700000000.'
    ),
});

export type LegalRequestInput = z.infer<typeof legalRequestSchema>;

/**
 * Reviews. The engagement is chosen from the eligible list rather than typed,
 * so only the rating and comment are user input here.
 */
export const reviewSchema = z.object({
  rating: z
    .number()
    .int()
    .min(1, 'Choose a rating from 1 to 5 stars.')
    .max(5, 'Choose a rating from 1 to 5 stars.'),
  comment: z
    .string()
    .trim()
    .min(10, 'Please write at least a sentence about your experience.')
    .max(2000, 'Keep the review under 2000 characters.'),
});

export type ReviewInput = z.infer<typeof reviewSchema>;

/** Optional selects post back `''` from the DOM; the API wants them absent. */
export const stripEmptyOptionals = <T extends Record<string, unknown>>(
  values: T
): Partial<T> => {
  const cleaned: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(values)) {
    if (value === '' || value === undefined || value === null) continue;
    cleaned[key] = value;
  }
  return cleaned as Partial<T>;
};

// ── Join application ────────────────────────────────────────────────────────
// Mirrors the server's rules so an applicant is told what is wrong before a
// round trip. The server remains the authority — these only save a request.

/**
 * A firm's roster entry.
 *
 * The practising number is required on every one: the firm is vouching for
 * these advocates, and an administrator verifies each number on LSK. A name
 * without a number is nothing a reviewer can check.
 */
/**
 * How many advocates make a firm. Mirrors MINIMUM_FIRM_ADVOCATES on the server.
 */
export const MINIMUM_FIRM_ADVOCATES = 2;

export const rosterEntrySchema = z.object({
  full_name: z.string().trim().min(1, 'Enter the advocate’s full name'),
  practising_number: z
    .string()
    .trim()
    .min(1, 'Every advocate needs a practising number'),
  // The firm's own practice areas are the union of its advocates', so an
  // advocate with none would add nothing to the firm's listing.
  practice_areas: z
    .array(z.string())
    .min(1, 'Select at least one practice area for this advocate'),
  focus: z.string().trim(),
});

export type RosterEntryInput = z.infer<typeof rosterEntrySchema>;

const contactShape = {
  // Both forms end in the same commitment, so it lives with the shared fields.
  accept_privacy: z.literal(true, {
    errorMap: () => ({
      message: 'Confirm you have read the privacy policy to apply',
    }),
  }),
  // Honeypot: no human sees this input, so anything in it is a bot. Kept in
  // the schema (rather than added at submit) so the field is typed and the
  // form owns it like any other.
  website: z.string().max(0).optional(),
  contact_email: z
    .string()
    .trim()
    .min(1, 'Enter an email address')
    .email('Enter a valid email address'),
  contact_phone: z.string().trim(),
  county: z.string(),
  city: z.string().trim(),
};

export const advocateApplicationSchema = z.object({
  ...contactShape,
  // An advocate speaks for themselves. A firm does not: its areas are read
  // off the advocates on its roster, so the firm form has no such field.
  practice_areas: z
    .array(z.string())
    .min(1, 'Select at least one practice area'),
  first_name: z.string().trim().min(1, 'Enter your first name as registered'),
  middle_name: z.string().trim(),
  last_name: z.string().trim().min(1, 'Enter your last name as registered'),
  practising_number: z.string().trim().min(1, 'Enter your practising number'),
});

export type AdvocateApplicationInput = z.infer<
  typeof advocateApplicationSchema
>;

export const firmApplicationSchema = z.object({
  ...contactShape,
  firm_name: z.string().trim().min(1, 'Enter the firm’s registered name'),
  kra_pin: z.string().trim().min(1, 'Enter the firm’s KRA PIN'),
  roster: z
    .array(rosterEntrySchema)
    // Two, not one: an advocate practising alone is an advocate, and the
    // marketplace lists them as one — with their own profile, reviews and
    // verification. The server refuses a one-advocate firm outright.
    .min(
      MINIMUM_FIRM_ADVOCATES,
      'A firm needs at least two advocates. If you practise on your own, apply as an advocate instead'
    )
    .superRefine((entries, ctx) => {
      // A repeated number is a form slip, not a real roster, and the server
      // rejects it — catching it here keeps the applicant out of a round trip.
      const seen = new Map<string, number>();
      entries.forEach((entry, index) => {
        const key = entry.practising_number.trim().toLowerCase();
        if (!key) return;
        const first = seen.get(key);
        if (first === undefined) {
          seen.set(key, index);
          return;
        }
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: [index, 'practising_number'],
          message: 'This practising number is already on the roster',
        });
      });
    }),
});

export type FirmApplicationInput = z.infer<typeof firmApplicationSchema>;

/** Setting a password from the approval link. */
export const activateAccountSchema = z
  .object({
    // The same rules registration enforces — the two screens both set a first
    // password, and having one accept what the other rejects is its own bug.
    password: z
      .string()
      .min(8, 'Use at least 8 characters')
      .regex(/[a-zA-Z]/, 'Include at least one letter')
      .regex(/\d/, 'Include at least one number'),
    confirm_password: z.string().min(1, 'Confirm your password'),
  })
  .refine((values) => values.password === values.confirm_password, {
    path: ['confirm_password'],
    message: 'The two passwords do not match',
  });

export type ActivateAccountInput = z.infer<typeof activateAccountSchema>;

// ── Advocate profile editing ────────────────────────────────────────────────
// Deliberately excludes name, practising number and practice areas: those were
// verified at approval and the server rejects changes to them, so offering an
// input that silently discards what you typed would be worse than showing the
// value as fixed.

export const advocateProfileSchema = z.object({
  display_name: z.string().trim().max(200),
  professional_title: z.string().trim().max(150),
  tagline: z.string().trim().max(160, 'Keep the headline under 160 characters'),
  biography: z.string().trim(),
  phone_number: z.string().trim().max(32),
  position: z.string(),
  years_of_experience: z.coerce
    .number()
    .int('Whole years only')
    .min(0, 'Cannot be negative')
    .max(70, 'That looks like a typo'),
  specializations: z.array(z.string()),
  languages: z.array(z.string()),
  county: z.string(),
  city: z.string().trim().max(120),
  office_area: z.string().trim().max(150),
  physical_address: z.string().trim().max(255),
  remote_consultation_available: z.boolean(),
});

export type AdvocateProfileInput = z.infer<typeof advocateProfileSchema>;

// ── Firm profile editing ────────────────────────────────────────────────────
// Excludes the registered name, KRA PIN and practice areas: verified at
// approval and rejected by the server, so they are displayed, not offered.

export const firmProfileSchema = z.object({
  trading_name: z.string().trim().max(200),
  tagline: z.string().trim().max(160, 'Keep the headline under 160 characters'),
  about: z.string().trim(),
  email: z
    .string()
    .trim()
    .email('Enter a valid email address')
    .or(z.literal('')),
  phone_number: z.string().trim().max(32),
  website: z
    .string()
    .trim()
    .url('Enter a full URL, including https://')
    .or(z.literal('')),
  year_established: z.coerce
    .number()
    .int('Whole years only')
    .min(1800, 'That looks like a typo')
    .max(new Date().getFullYear(), 'That is in the future')
    .or(z.literal(0)),
  number_of_advocates: z.coerce.number().int().min(0).max(2000),
  specializations: z.array(z.string()),
  languages: z.array(z.string()),
});

export type FirmProfileInput = z.infer<typeof firmProfileSchema>;

/**
 * A firm asking for an advocate to be added to its roster after approval.
 *
 * The same fields as a roster entry on the application, for the same reasons:
 * the practising number is what an administrator verifies, and the practice
 * areas are what the firm will be listed under once the advocate is added.
 */
export const rosterRequestSchema = z.object({
  full_name: z.string().trim().min(1, 'Enter the advocate’s full name'),
  practising_number: z
    .string()
    .trim()
    .min(1, 'Enter the practising number — it is what we verify'),
  practice_areas: z
    .array(z.string())
    .min(1, 'Select at least one practice area for this advocate'),
  focus: z.string().trim(),
});

export type RosterRequestInput = z.infer<typeof rosterRequestSchema>;
