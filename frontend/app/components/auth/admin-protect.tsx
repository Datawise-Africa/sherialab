import type { ReactNode } from 'react';

import { Protect } from '~/components/auth/protect';

/**
 * Kept as a name, not a second implementation — `Protect` owns the logic now.
 */
export function AdminProtect({ children }: Readonly<{ children: ReactNode }>) {
  return <Protect require="superuser">{children}</Protect>;
}
