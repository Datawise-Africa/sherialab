import { z } from 'zod';

const googleTagIdPattern = /^(?:G|GT|GTM|AW|DC)-[A-Z0-9-]+$/i;

export const envSchema = z.object({
  VITE_API_BASE_URL: z.string().url(),
  VITE_APP_NAME: z.string().default('Sheria Lab'),
  VITE_APP_VERSION: z.string().default('1.0.0'),
  VITE_SITE_URL: z.string().url().default('https://sherialab.com'),
  VITE_GTAG_ID: z
    .string()
    .regex(googleTagIdPattern, 'Invalid Google tag ID')
    .optional(),
  VITE_SENTRY_DSN: z.string().url().optional(),
  VITE_SENTRY_ENVIRONMENT: z.string().optional(),
  VITE_ENABLE_DEVTOOLS: z
    .string()
    .transform((value) => value === 'true')
    .optional(),
  VITE_NOINDEX: z
    .string()
    .transform((value) => value === 'true')
    .optional(),
});

export type Env = z.infer<typeof envSchema>;
