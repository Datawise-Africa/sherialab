/**
 * A progress bar for route transitions.
 *
 * React Router keeps the *current* page on screen while the next route's
 * loaders and chunk resolve. That is the right default — it beats a blank
 * screen — but with nothing indicating the wait, the URL changes and the old
 * page sits there looking like the destination. Navigating to
 * `/marketplace/reviews` showed the Conversations page for over three seconds
 * under the new URL (G7).
 *
 * So: a bar at the top edge while a navigation is in flight, and `aria-busy`
 * on the document so assistive tech is told the same thing rather than being
 * left reading stale content.
 */

import { useEffect, useState } from 'react';
import { useNavigation } from 'react-router';

import { cn } from '~/lib/utils';

export function RouteProgress() {
  const navigation = useNavigation();
  const isNavigating = navigation.state !== 'idle';
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (isNavigating) {
      // A transition that resolves in 80ms should not flash a bar; one that
      // takes three seconds has to say so.
      const timer = setTimeout(() => setVisible(true), 120);
      return () => clearTimeout(timer);
    }
    setVisible(false);
  }, [isNavigating]);

  useEffect(() => {
    const root = globalThis.document?.documentElement;
    if (!root) return;
    if (visible) root.setAttribute('aria-busy', 'true');
    else root.removeAttribute('aria-busy');
    return () => root.removeAttribute('aria-busy');
  }, [visible]);

  return (
    <div
      aria-hidden
      className={cn(
        'pointer-events-none fixed inset-x-0 top-0 z-[100] h-0.5 transition-opacity duration-200',
        visible ? 'opacity-100' : 'opacity-0'
      )}
    >
      <div
        className={cn(
          'h-full w-full origin-left bg-gold-400',
          visible && 'animate-route-progress'
        )}
      />
    </div>
  );
}
