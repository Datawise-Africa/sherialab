import {
  QueryClient,
  QueryClientProvider,
  useQueryClient,
} from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { useAppSelector } from '~/store/hooks';

const TanStackDevtools = import.meta.env.DEV
  ? lazy(() =>
      import('@tanstack/react-devtools').then((m) => ({
        default: m.TanStackDevtools,
      }))
    )
  : null;

const ReactQueryDevtoolsPanel = import.meta.env.DEV
  ? lazy(() =>
      import('@tanstack/react-query-devtools').then((m) => ({
        default: m.ReactQueryDevtoolsPanel,
      }))
    )
  : null;

/**
 * Throws away the query cache whenever the signed-in account changes.
 *
 * Every query key here is global — `['auth','me']`, `['marketplace','me',...]`,
 * the inbox, the conversations. None of them mention *whose* data they hold, so
 * without this the cache outlives the session that filled it. Signing in as an
 * advocate after a client left the previous account's answers in place, which
 * is why the menu kept saying "client" until a hard refresh evicted them.
 *
 * The stale menu was the visible half. The other half is that the incoming
 * account was being served the outgoing account's inbox and profile until each
 * query happened to refetch — with `refetchOnWindowFocus` off and a five-minute
 * default `staleTime`, that window is long.
 *
 * Clearing everything, rather than the account-scoped keys, is deliberate: a
 * list of "keys that are safe to keep" is a list that will drift out of date
 * the first time someone adds a query. Public data simply refetches.
 */
function AuthCacheBoundary({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const accountId = useAppSelector((state) => state.auth.user?.id ?? null);
  // `undefined` distinguishes "not observed yet" from "signed out", so the
  // first observation after mount adopts the identity instead of clearing a
  // cache that legitimately belongs to the session being restored.
  const seen = useRef<string | null | undefined>(undefined);

  useEffect(() => {
    if (seen.current === undefined) {
      seen.current = accountId;
      return;
    }
    if (seen.current === accountId) return;
    seen.current = accountId;
    queryClient.clear();
  }, [accountId, queryClient]);

  return <>{children}</>;
}

export function QueryProvider({ children }: { children: ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 1000 * 60 * 5, // 5 minutes
            refetchOnWindowFocus: false,
            retry: 1,
          },
        },
      })
  );

  return (
    <QueryClientProvider client={queryClient}>
      <AuthCacheBoundary>{children}</AuthCacheBoundary>
      {import.meta.env.DEV && TanStackDevtools && ReactQueryDevtoolsPanel && (
        <Suspense fallback={null}>
          <TanStackDevtools
            plugins={[
              {
                name: 'TanStack Query',
                render: (
                  <Suspense fallback={null}>
                    <ReactQueryDevtoolsPanel />
                  </Suspense>
                ),
                defaultOpen: false,
              },
            ]}
          />
        </Suspense>
      )}
    </QueryClientProvider>
  );
}
