/**
 * Feature flags as the client sees them.
 *
 * The shape and the defaults live here, not in `features.server.ts`: importing
 * a runtime value from a `.server` module into a component pulls a server-only
 * module into the browser bundle, and the app stops hydrating — which shows up
 * as forms doing native submits rather than as an error.
 *
 * Values come from the root loader, so a component only sees what the server
 * decided for this request. The default keeps the error boundary — which
 * renders outside the route tree — working instead of crashing on a missing
 * context.
 */

import { createContext, useContext } from 'react';

export type FeatureFlags = {
  /** The whole marketplace surface: directory, requests, reviews, dashboards. */
  marketplace: boolean;
};

export const defaultFeatureFlags: FeatureFlags = {
  marketplace: true,
};

const FeaturesContext = createContext<FeatureFlags>(defaultFeatureFlags);

export function FeaturesProvider({
  value,
  children,
}: Readonly<{ value: FeatureFlags; children: React.ReactNode }>) {
  return (
    <FeaturesContext.Provider value={value}>
      {children}
    </FeaturesContext.Provider>
  );
}

export function useFeatures(): FeatureFlags {
  return useContext(FeaturesContext);
}
