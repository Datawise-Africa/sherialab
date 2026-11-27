/**
 * Auth React Query read hooks.
 */

import { useQuery } from '@tanstack/react-query';
import { authClient } from '~/lib/api/client';
import type { UserPayload } from '~/lib/schema/auth.schema';
import { normalizeUser } from '~/lib/schema/auth.schema';
import { authKeys } from './query-keys';

export const useUserProfileQuery = (enabled = true) => {
  return useQuery({
    queryKey: authKeys.me(),
    queryFn: async () => {
      const response = await authClient.get<UserPayload>('/auth/profile/');
      return normalizeUser(response.data);
    },
    enabled,
    staleTime: 1000 * 60 * 5,
  });
};
