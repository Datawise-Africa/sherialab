/**
 * Makes the client agree with the server about who is signed in.
 *
 * The cookie is the only source of truth now, and the server has already read
 * it. This copies that answer into the store on every load, which matters in
 * both directions:
 *
 *  - a session that ended elsewhere (refresh expired, signed out in another
 *    tab) clears the stale user redux-persist restored from localStorage,
 *    rather than rendering a signed-in shell that cannot load anything;
 *  - a session that exists is in the store before the first paint, so nothing
 *    has to flash signed-out and correct itself.
 */

import { useEffect } from 'react';

import { useAppDispatch } from '~/store/hooks';
import { hydrateSession } from '~/store/slices/auth-slice';
import { normalizeUser, type RawUser } from '~/lib/schema/auth.schema';

export function SessionSync({ user }: Readonly<{ user: RawUser | null }>) {
  const dispatch = useAppDispatch();

  useEffect(() => {
    dispatch(hydrateSession(user ? normalizeUser(user) : null));
    // The server's answer only changes across a document load, and `user` is a
    // fresh object each render — comparing the email is what actually changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id, user?.email, user?.account_type, user?.is_superuser]);

  return null;
}
