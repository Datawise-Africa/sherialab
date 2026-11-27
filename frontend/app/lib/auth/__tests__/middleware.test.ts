/**
 * Route guards, which decide what renders at all.
 *
 * These run on the server before a byte of the page is produced, so they are
 * the thing that stops a typed URL showing a surface that is not yours. The
 * API refuses the same calls independently — this is about what a person sees,
 * not about what the data allows.
 *
 * Every case here asserts *where* a refused visitor lands, because that is the
 * difference between a rule and a dead end: an advocate who opens the client
 * dashboard belongs on their own, not at a sign-in form for an account they
 * are already signed into.
 */

import { afterEach, describe, expect, it, vi } from 'vitest';

import type { SessionUser } from '../session.server';

const getSessionUser = vi.fn();

vi.mock('../session.server', () => ({
  getSessionUser: (...args: unknown[]) => getSessionUser(...args),
}));

const {
  requireClient,
  requireProfessional,
  requireSuperuser,
  requireSession,
  redirectIfSignedIn,
  refuseAdminBrowsing,
} = await import('../middleware.server');

const CLIENT: SessionUser = {
  id: '1',
  email: 'client@example.com',
  account_type: 'client',
  is_verified: true,
  is_active: true,
  is_superuser: false,
};

const ADVOCATE: SessionUser = { ...CLIENT, account_type: 'lawyer' };
const FIRM: SessionUser = { ...CLIENT, account_type: 'firm_admin' };
const ADMIN: SessionUser = { ...CLIENT, is_superuser: true };

/** The middleware signature, reduced to what these guards actually read. */
function args(url = 'https://sheria.test/dashboard/client') {
  return {
    request: new Request(url),
    context: { set: vi.fn() },
  } as never;
}

/** Guards signal refusal by throwing a redirect Response. */
async function destinationOf(run: () => Promise<void>) {
  try {
    await run();
  } catch (thrown) {
    if (thrown instanceof Response) return thrown.headers.get('Location');
    throw thrown;
  }
  return null;
}

afterEach(() => {
  getSessionUser.mockReset();
});

describe('requireClient', () => {
  it('lets a client through', async () => {
    getSessionUser.mockResolvedValue(CLIENT);
    expect(await destinationOf(() => requireClient(args()))).toBeNull();
  });

  it('sends an advocate to their own dashboard, not to a login form', async () => {
    getSessionUser.mockResolvedValue(ADVOCATE);
    expect(await destinationOf(() => requireClient(args()))).toBe('/dashboard');
  });

  it('sends a firm to its own dashboard', async () => {
    getSessionUser.mockResolvedValue(FIRM);
    expect(await destinationOf(() => requireClient(args()))).toBe('/dashboard');
  });

  it('sends an administrator to the admin surface', async () => {
    getSessionUser.mockResolvedValue(ADMIN);
    expect(await destinationOf(() => requireClient(args()))).toBe(
      '/admin/dashboard'
    );
  });

  it('sends a signed-out visitor to sign in, and back afterwards', async () => {
    getSessionUser.mockResolvedValue(null);
    const destination = await destinationOf(() =>
      requireClient(args('https://sheria.test/marketplace/requests?page=2'))
    );

    expect(destination).toContain('/login');
    expect(destination).toContain(
      encodeURIComponent('/marketplace/requests?page=2')
    );
  });
});

describe('requireProfessional', () => {
  it('lets an advocate and a firm through', async () => {
    for (const user of [ADVOCATE, FIRM]) {
      getSessionUser.mockResolvedValue(user);
      expect(await destinationOf(() => requireProfessional(args()))).toBeNull();
    }
  });

  it('offers a client the way in rather than a refusal', async () => {
    getSessionUser.mockResolvedValue(CLIENT);
    expect(await destinationOf(() => requireProfessional(args()))).toBe(
      '/join-marketplace'
    );
  });

  it('no longer lets an administrator borrow a practice', async () => {
    // Oversight is not participation: the API refuses a superuser here too.
    getSessionUser.mockResolvedValue(ADMIN);
    expect(await destinationOf(() => requireProfessional(args()))).toBe(
      '/admin/dashboard'
    );
  });
});

describe('requireSuperuser', () => {
  it('lets an administrator through', async () => {
    getSessionUser.mockResolvedValue(ADMIN);
    expect(await destinationOf(() => requireSuperuser(args()))).toBeNull();
  });

  it('sends everyone else home, not to a sign-in form', async () => {
    for (const user of [CLIENT, ADVOCATE, FIRM]) {
      getSessionUser.mockResolvedValue(user);
      expect(await destinationOf(() => requireSuperuser(args()))).toBe('/');
    }
  });
});

describe('requireSession', () => {
  it('asks only for a session, whoever holds it', async () => {
    for (const user of [CLIENT, ADVOCATE, FIRM, ADMIN]) {
      getSessionUser.mockResolvedValue(user);
      expect(await destinationOf(() => requireSession(args()))).toBeNull();
    }
  });
});

describe('redirectIfSignedIn', () => {
  it('sends each account to the place that is theirs', async () => {
    const expected = [
      [CLIENT, '/'],
      [ADVOCATE, '/dashboard'],
      [FIRM, '/dashboard'],
      [ADMIN, '/admin/dashboard'],
    ] as const;

    for (const [user, destination] of expected) {
      getSessionUser.mockResolvedValue(user);
      expect(
        await destinationOf(() =>
          redirectIfSignedIn(args('https://sheria.test/login'))
        )
      ).toBe(destination);
    }
  });

  it('leaves a signed-out visitor on the form', async () => {
    getSessionUser.mockResolvedValue(null);
    expect(
      await destinationOf(() =>
        redirectIfSignedIn(args('https://sheria.test/login'))
      )
    ).toBeNull();
  });
});

describe('refuseAdminBrowsing', () => {
  it('sends an administrator to their own surface', async () => {
    getSessionUser.mockResolvedValue(ADMIN);
    expect(
      await destinationOf(() =>
        refuseAdminBrowsing(args('https://sheria.test/find-legal-help'))
      )
    ).toBe('/admin/dashboard');
  });

  it('leaves the public entrance public', async () => {
    // Anonymous browsing is how the marketplace is found at all, and a client
    // browsing it is the entire point.
    for (const user of [null, CLIENT]) {
      getSessionUser.mockResolvedValue(user);
      expect(
        await destinationOf(() =>
          refuseAdminBrowsing(args('https://sheria.test/find-legal-help'))
        )
      ).toBeNull();
    }
  });

  it('does not stand in a professional’s way', async () => {
    // They cannot contact anyone from here — the API and the Contact control
    // both say so — but looking at the directory they are listed in is not
    // something to bounce them out of.
    getSessionUser.mockResolvedValue(ADVOCATE);
    expect(
      await destinationOf(() =>
        refuseAdminBrowsing(args('https://sheria.test/find-legal-help'))
      )
    ).toBeNull();
  });
});
