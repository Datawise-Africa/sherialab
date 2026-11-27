/**
 * The navigation is where "who is who" becomes visible, so it is tested as a
 * contract rather than as markup: for each account, exactly which destinations
 * exist.
 *
 * The assertions are mostly about what is *absent*. An advocate who can see
 * "Find a lawyer" has been told they can brief one; an administrator who can
 * see "My requests" has been told they are a customer. Neither is true.
 */

import { describe, expect, it } from 'vitest';

import { buildNavSections } from '../app-nav';

type Account = Parameters<typeof buildNavSections>[0];

const base: Account = {
  accountType: 'client',
  isProfessional: false,
  isRoleKnown: true,
  dashboardPath: '/dashboard/client',
  isSuperuser: false,
  marketplace: true,
};

const labels = (account: Partial<Account>) =>
  buildNavSections({ ...base, ...account }).flatMap((section) =>
    section.items.map((item) => item.label)
  );

const sectionLabels = (account: Partial<Account>) =>
  buildNavSections({ ...base, ...account }).map((section) => section.label);

const CLIENT = {};

const ADVOCATE: Partial<Account> = {
  accountType: 'lawyer',
  isProfessional: true,
  dashboardPath: '/dashboard/lawyer',
};

const FIRM: Partial<Account> = {
  accountType: 'firm_admin',
  isProfessional: true,
  dashboardPath: '/dashboard/firm',
};

const ADMIN: Partial<Account> = { isSuperuser: true };

describe('a client', () => {
  it('gets the research tools and the client side of the marketplace', () => {
    expect(labels(CLIENT)).toEqual([
      'Home',
      'Ask Sheria Lab',
      'Legal research',
      'Constitution',
      'Find a lawyer',
      'My requests',
      'Messages',
      'My reviews',
      'Dashboard',
      'Join as an advocate',
    ]);
  });
});

describe('an advocate', () => {
  it('answers requests rather than sending them', () => {
    const items = labels(ADVOCATE);

    expect(items).toContain('Requests');
    expect(items).not.toContain('My requests');
    expect(items).not.toContain('Find a lawyer');
  });

  it('is not invited to join what they have already joined', () => {
    expect(labels(ADVOCATE)).not.toContain('Join as an advocate');
  });

  it('keeps the research tools', () => {
    expect(labels(ADVOCATE)).toEqual(
      expect.arrayContaining([
        'Ask Sheria Lab',
        'Legal research',
        'Constitution',
      ])
    );
  });

  it('has no reviews of its own to write', () => {
    // Reviews about them live on their dashboard; a review is a client's
    // account of being represented, so there is nothing here to author.
    expect(labels(ADVOCATE)).not.toContain('My reviews');
  });

  it('is labelled as a practice, not a marketplace', () => {
    expect(sectionLabels(ADVOCATE)).toEqual(['Research', 'Practice']);
  });
});

describe('a firm', () => {
  it('cannot ask other advocates for help', () => {
    const items = labels(FIRM);

    expect(items).not.toContain('Find a lawyer');
    expect(items).not.toContain('My requests');
    expect(items).toContain('Requests');
  });

  it('gets its own section and its own dashboard', () => {
    expect(sectionLabels(FIRM)).toEqual(['Research', 'Firm']);
    expect(
      buildNavSections({ ...base, ...FIRM })
        .flatMap((section) => section.items)
        .find((item) => item.label === 'Dashboard')?.to
    ).toBe('/dashboard/firm');
  });
});

describe('an administrator', () => {
  it('sees oversight and nothing else', () => {
    expect(labels(ADMIN)).toEqual([
      'Overview',
      'System logs',
      'Chat logs',
      'Applications',
      'Moderation',
      'Reported reviews',
    ]);
  });

  it('is not a participant in the marketplace', () => {
    const items = labels(ADMIN);

    for (const forbidden of [
      'Find a lawyer',
      'My requests',
      'Requests',
      'My reviews',
      'Messages',
      'Dashboard',
    ]) {
      expect(items).not.toContain(forbidden);
    }
  });

  it('stays an administrator even with a professional account type', () => {
    // Whatever the column says, a superuser is here to oversee.
    expect(labels({ ...ADVOCATE, ...ADMIN })).toEqual(labels(ADMIN));
  });
});

describe('before the role is known', () => {
  it('offers nothing role-specific rather than guessing client', () => {
    // Guessing is what put "Join as an advocate" in front of advocates.
    expect(labels({ isRoleKnown: false })).toEqual([
      'Home',
      'Ask Sheria Lab',
      'Legal research',
      'Constitution',
    ]);
  });
});

describe('with the marketplace switched off', () => {
  it('leaves only the research tools', () => {
    expect(labels({ marketplace: false })).toEqual([
      'Home',
      'Ask Sheria Lab',
      'Legal research',
      'Constitution',
    ]);
  });

  it('still gives an administrator their surfaces', () => {
    // The flag hides a product area from users, not the tools for running it.
    expect(labels({ ...ADMIN, marketplace: false })).toContain('System logs');
  });
});
