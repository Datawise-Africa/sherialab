import { Toaster } from 'react-hot-toast';
import { RouteProgress } from '~/components/route-progress';
import {
  Links,
  Meta,
  Outlet,
  Scripts,
  ScrollRestoration,
  isRouteErrorResponse,
} from 'react-router';
import type { Route } from './+types/root';
import { StoreProvider } from '~/lib/providers/store-provider';
import { QueryProvider } from '~/lib/providers/query-provider';
import { AuthWallModal } from '~/components/auth/auth-wall-modal';
import { ErrorScreen } from '~/components/error-screen';
import { FeaturesProvider } from '~/lib/features';
import { getFeatureFlags } from '~/lib/features.server';
import { getSessionUser } from '~/lib/auth/session.server';
import { SessionSync } from '~/components/auth/session-sync';
import { env } from '~/lib/env';
import { loadGTagScripts } from '~/lib/utils/add-google-tag';
import './app.css';

const baseUrl = env.VITE_SITE_URL;
const seoStructuredData = [
  {
    '@context': 'https://schema.org',
    '@type': 'Organization',
    name: 'Datawise Africa',
    url: 'https://datawiseafrica.com',
    sameAs: ['https://www.linkedin.com/company/datawise-africa'],
  },
  {
    '@context': 'https://schema.org',
    '@type': 'WebSite',
    name: 'Sheria Lab',
    description:
      'AI-powered legal research for exploring Kenyan case law and legal questions.',
    url: baseUrl,
    publisher: {
      '@type': 'Organization',
      name: 'Datawise Africa',
    },
  },
  {
    '@context': 'https://schema.org',
    '@type': 'ItemList',
    name: 'Primary Site Navigation',
    itemListElement: [
      {
        '@type': 'SiteNavigationElement',
        position: 1,
        name: 'Home',
        url: baseUrl,
      },
      {
        '@type': 'SiteNavigationElement',
        position: 2,
        name: 'Search',
        url: `${baseUrl}/search`,
      },
      {
        '@type': 'SiteNavigationElement',
        position: 3,
        name: 'Chatbot',
        url: `${baseUrl}/chatbot`,
      },
    ],
  },
];

export function Layout({ children }: { children: React.ReactNode }) {
  /**
   * Google Analytics Tracking ID — set it in the environment variable VITE_GTAG_ID
   */
  const GTAG = env.VITE_GTAG_ID;
  return (
    <html lang="en">
      <head>
        <meta charSet="UTF-8" />
        {/* The brand mark, not the scaffold placeholder it shipped with. */}
        <link rel="icon" type="image/png" href="/logo-icon.png" />
        {/* The header wordmark is on every page; preloading the 21KB mark is
            what stops it painting late on a client navigation (G6). */}
        <link rel="preload" as="image" href="/logo-icon.png" />
        <link rel="apple-touch-icon" href="/logo-icon.png" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <Meta />
        <Links />
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{
            __html: JSON.stringify(seoStructuredData),
          }}
        />
        {GTAG && (
          <>
            <script
              async
              src={`https://www.googletagmanager.com/gtag/js?id=${GTAG}`}
            ></script>
            <script dangerouslySetInnerHTML={loadGTagScripts(GTAG)}></script>
          </>
        )}
      </head>
      <body>
        {children}
        <ScrollRestoration />
        <Scripts />
      </body>
    </html>
  );
}

/**
 * Flags are resolved per request so the same build can run with a feature on in
 * one environment and off in another — see `lib/features.server.ts`.
 */
export async function loader({ request }: Route.LoaderArgs) {
  // Who is signed in, decided on the server from the cookie. This is what
  // ends the flash: the first paint already knows, instead of rendering the
  // signed-out shell and swapping after rehydration (G1/G8/L2).
  return {
    features: getFeatureFlags(),
    user: await getSessionUser(request),
  };
}

export default function App({ loaderData }: Route.ComponentProps) {
  return (
    <FeaturesProvider value={loaderData.features}>
      <StoreProvider>
        <SessionSync user={loaderData.user} />
        <QueryProvider>
          {/* Route transitions keep the previous page on screen; without this
              the URL changes and stale content reads as the destination. */}
          <RouteProgress />
          <Outlet />
          {/* App-wide: opened by the axios 403 interceptor on the free-usage wall */}
          <AuthWallModal />
          {/*
          Nothing rendered toasts before this: `toastUtils`, `CustomToast` and
          the toast-demo route all existed, but no <Toaster /> was ever mounted,
          so every toast.custom() call was silently dropped. Mounted once here
          rather than per-layout so it also covers the standalone routes —
          join-marketplace and activate sit outside every layout shell.
        */}
          <Toaster position="top-right" />
        </QueryProvider>
      </StoreProvider>
    </FeaturesProvider>
  );
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  let message = 'Oops!';
  let details = 'An unexpected error occurred.';
  let stack: string | undefined;

  if (isRouteErrorResponse(error)) {
    message = error.status === 404 ? 'Page not found' : 'Something went wrong';
    details =
      error.status === 404
        ? "That page doesn't exist, or it moved. The links below still work."
        : error.statusText || details;
  } else if (import.meta.env.DEV && error instanceof Error) {
    details = error.message;
    stack = error.stack;
  }

  return <ErrorScreen title={message} details={details} stack={stack} />;
}
