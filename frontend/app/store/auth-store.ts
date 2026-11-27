import { useAppDispatch, useAppSelector } from '~/store/hooks';
import {
  setAuth,
  hydrateSession,
  updateUser,
  clearAuth,
} from '~/store/slices/auth-slice';
import type { User } from '~/lib/schema/auth.schema';

/**
 * Redux-backed auth hook — exposes a selector-friendly interface
 * mirroring the previous Zustand useAuthStore.
 */
export function useAuthStore<T>(
  selector: (state: ReturnType<typeof buildAuthState>) => T
): T {
  const dispatch = useAppDispatch();
  const auth = useAppSelector((s) => s.auth);
  const state = buildAuthState(auth, dispatch);
  return selector(state);
}

function buildAuthState(
  auth: {
    user: User | null;
    isAuthenticated: boolean;
  },
  dispatch: ReturnType<typeof useAppDispatch>
) {
  return {
    user: auth.user,
    isAuthenticated: auth.isAuthenticated,
    setAuth: (user: User) => dispatch(setAuth({ user })),
    hydrateSession: (user: User | null) => dispatch(hydrateSession(user)),
    updateUser: (user: User) => dispatch(updateUser(user)),
    clearAuth: () => dispatch(clearAuth()),
    logout: () => dispatch(clearAuth()),
    checkAuth: () => {},
  };
}

export { useAppSelector as useAuthSelector } from '~/store/hooks';
