import { Outlet } from 'react-router';

import { AdminProtect } from '~/components/auth/admin-protect';
import { requireSuperuser } from '~/lib/auth/middleware.server';

/**
 * Admin is a section of the app, not a separate application.
 *
 * It used to ship its own sidebar, its own brand block and its own log-out
 * button, which is why there was no way back to the product except guessing
 * that the wordmark was a link — and why crossing into `/admin` meant a hard
 * switch from the app's chrome to a different one. Now it nests inside the
 * same shell as everything else and contributes an "Admin" section to the
 * rail; all this layout still owns is the superuser guard and the page gutter.
 */
export default function AdminLayout() {
  return (
    <AdminProtect>
      <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        <Outlet />
      </div>
    </AdminProtect>
  );
}

/**
 * Refused on the server, before this route renders a byte.
 *
 * `.server` so it never reaches the browser bundle. The in-page guard stays as
 * the answer for a client-side navigation; this is what stops a typed URL from
 * rendering the surface at all, rather than showing it and bouncing.
 */
export const middleware = [requireSuperuser];
