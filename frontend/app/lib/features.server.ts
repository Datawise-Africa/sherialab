/**
 * Feature flags, read from the server environment on every request.
 *
 * Deliberately **not** `import.meta.env`: Vite bakes `VITE_*` into the bundle
 * at build time, so flipping one there means a rebuild and a redeploy. These
 * are read from `process.env` in the root loader instead, so the same artifact
 * can run with the marketplace on in staging and off in production — an env
 * change and a restart, no deploy.
 *
 * Unset means on. A flag that must be explicitly enabled everywhere is a flag
 * someone forgets to enable.
 */

import { defaultFeatureFlags, type FeatureFlags } from '~/lib/features';

function readFlag(name: string, fallback: boolean): boolean {
  const raw = process.env[name];
  if (raw === undefined || raw === '') return fallback;
  return !['false', '0', 'off', 'no'].includes(raw.trim().toLowerCase());
}

export function getFeatureFlags(): FeatureFlags {
  return {
    marketplace: readFlag(
      'FEATURE_MARKETPLACE',
      defaultFeatureFlags.marketplace
    ),
  };
}
