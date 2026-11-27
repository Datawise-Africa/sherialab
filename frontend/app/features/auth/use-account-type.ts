/**
 * Who is signed in, in marketplace terms.
 *
 * `account_type` is promoted server-side the moment someone creates an advocate
 * or firm profile, which means the copy sitting in the auth store goes stale
 * mid-session — the user finishes the join wizard and their menu would still
 * say "client" until the next login. This hook re-reads `/auth/profile/` while
 * signed in and writes any change back to the store, so the professional
 * entries appear as soon as the wizard is submitted.
 */

import { useEffect } from 'react';
import { useAuthStore } from '~/store/auth-store';
import type { AccountType } from '~/lib/schema/auth.schema';
import { useUserProfileQuery } from './queries';

export type AccountRole = {
  accountType: AccountType;
  /** Has an advocate or firm-admin hat — i.e. sees professional surfaces. */
  isProfessional: boolean;
  isLawyer: boolean;
  isFirmAdmin: boolean;
  /**
   * Whether the role is actually known yet. `false` while the first profile
   * fetch is in flight on an account with nothing usable persisted, and after
   * that fetch fails. Callers that would otherwise treat "unknown" as "client"
   * must check this first.
   */
  isRoleKnown: boolean;
  /** The dashboard this account should land on from a bare `/dashboard`. */
  dashboardPath: string;
};

const DASHBOARD_BY_TYPE: Record<AccountType, string> = {
  client: '/dashboard/client',
  lawyer: '/dashboard/lawyer',
  firm_admin: '/dashboard/firm',
};

export function useAccountRole(): AccountRole {
  const user = useAuthStore((state) => state.user);
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const updateUser = useAuthStore((state) => state.updateUser);

  const profileQuery = useUserProfileQuery(isAuthenticated && !!user);
  const fresh = profileQuery.data;

  useEffect(() => {
    if (!user || !fresh) return;
    if (fresh.account_type === user.account_type) return;
    updateUser({ ...user, account_type: fresh.account_type });
    // `updateUser` is rebuilt every render by the store wrapper, so depending on
    // it here would loop; the account type is the only thing this reconciles.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fresh?.account_type, user?.account_type]);

  // `null` is "nobody has told us yet", which is not the same fact as `client`.
  // Collapsing the two is what put "Join as an advocate or firm" in front of
  // advocates: the menu rendered before the profile fetch resolved, read the
  // default as an answer, and offered to sign them up for what they already
  // have. Callers get the distinction and decide what to do while it holds.
  const resolved: AccountType | null =
    fresh?.account_type ?? user?.account_type ?? null;
  const accountType: AccountType = resolved ?? 'client';

  return {
    accountType,
    isProfessional: accountType !== 'client',
    isLawyer: accountType === 'lawyer',
    isFirmAdmin: accountType === 'firm_admin',
    isRoleKnown: resolved !== null,
    dashboardPath: DASHBOARD_BY_TYPE[accountType] ?? DASHBOARD_BY_TYPE.client,
  };
}
