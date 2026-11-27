/**
 * The application schemas mirror the server's rules.
 *
 * These lock in the one asymmetry that is easy to undo by accident: an
 * advocate states their own practice areas, a firm never states any. A firm is
 * listed under what the advocates on its roster practise, so the areas are
 * collected per roster entry and required there.
 */

import { describe, expect, it } from 'vitest';

import {
  advocateApplicationSchema,
  firmApplicationSchema,
} from '~/lib/schema/marketplace.schema';

const advocate = {
  contact_email: 'aisha@example.com',
  contact_phone: '',
  county: '',
  city: '',
  accept_privacy: true as const,
  first_name: 'Aisha',
  middle_name: '',
  last_name: 'Wanjiru',
  practising_number: 'LSK/2019/04412',
  practice_areas: ['1'],
};

const firm = {
  contact_email: 'admin@mwangico.example',
  contact_phone: '',
  county: '',
  city: '',
  accept_privacy: true as const,
  firm_name: 'Mwangi & Company Advocates',
  kra_pin: 'P051234567X',
  roster: [
    {
      full_name: 'Peter Mwangi',
      practising_number: 'LSK/2005/00121',
      practice_areas: ['1'],
      focus: '',
    },
    {
      full_name: 'Grace Otieno',
      practising_number: 'LSK/2014/03310',
      practice_areas: ['2'],
      focus: '',
    },
  ],
};

describe('advocateApplicationSchema', () => {
  it('accepts an advocate who states their practice areas', () => {
    expect(advocateApplicationSchema.safeParse(advocate).success).toBe(true);
  });

  it('requires at least one practice area', () => {
    const result = advocateApplicationSchema.safeParse({
      ...advocate,
      practice_areas: [],
    });
    expect(result.success).toBe(false);
  });
});

describe('firmApplicationSchema', () => {
  it('accepts a firm that states none of its own practice areas', () => {
    const result = firmApplicationSchema.safeParse(firm);
    expect(result.success).toBe(true);
    // The field is not merely optional — it is not part of the firm's shape,
    // so nothing is sent for the server to have to ignore.
    expect(result.success && 'practice_areas' in result.data).toBe(false);
  });

  it('requires every advocate on the roster to have a practice area', () => {
    const result = firmApplicationSchema.safeParse({
      ...firm,
      roster: [{ ...firm.roster[0], practice_areas: [] }, firm.roster[1]],
    });
    expect(result.success).toBe(false);
    expect(result.error?.issues[0]?.path).toEqual([
      'roster',
      0,
      'practice_areas',
    ]);
  });

  it('refuses a sole practitioner listing themselves as a firm', () => {
    const result = firmApplicationSchema.safeParse({
      ...firm,
      roster: firm.roster.slice(0, 1),
    });
    expect(result.success).toBe(false);
    expect(result.error?.issues[0]?.message).toMatch(/at least two advocates/);
  });

  it('still refuses a roster with no advocates', () => {
    expect(
      firmApplicationSchema.safeParse({ ...firm, roster: [] }).success
    ).toBe(false);
  });
});
