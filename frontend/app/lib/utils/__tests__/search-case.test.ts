import { describe, expect, it } from 'vitest';
import type { SearchCase } from '~/lib/types/search';
import {
  getCaseTitle,
  getCaseCitation,
  getCaseCourt,
  getCaseJudge,
  getCaseSummary,
  getCaseTags,
  getCaseContent,
  findFacetMatch,
} from '../search-case';

const makeCase = (overrides: Partial<SearchCase> = {}): SearchCase => ({
  id: 1,
  ...overrides,
});

describe('getCaseTitle', () => {
  it('prefers case_name', () => {
    expect(getCaseTitle(makeCase({ case_name: 'Republic v Smith' }))).toBe(
      'Republic v Smith'
    );
  });

  it('falls back through title, parties, citation, case_number', () => {
    expect(getCaseTitle(makeCase({ title: 'Title' }))).toBe('Title');
    expect(getCaseTitle(makeCase({ parties: 'A v B' }))).toBe('A v B');
  });

  it('returns Case <id> when nothing available', () => {
    expect(getCaseTitle(makeCase())).toBe('Case 1');
  });
});

describe('getCaseCitation', () => {
  it('prefers media_neutral_citation', () => {
    expect(
      getCaseCitation(makeCase({ media_neutral_citation: '[2024] KEHC 1' }))
    ).toBe('[2024] KEHC 1');
  });

  it('returns No citation as fallback', () => {
    expect(getCaseCitation(makeCase())).toBe('No citation');
  });
});

describe('getCaseCourt', () => {
  it('prefers court_name', () => {
    expect(getCaseCourt(makeCase({ court_name: 'High Court' }))).toBe(
      'High Court'
    );
  });

  it('falls back to Unknown court', () => {
    expect(getCaseCourt(makeCase())).toBe('Unknown court');
  });
});

describe('getCaseJudge', () => {
  it('returns judges field', () => {
    expect(getCaseJudge(makeCase({ judges: 'Justice A' }))).toBe('Justice A');
  });

  it('falls back to judge field', () => {
    expect(getCaseJudge(makeCase({ judge: 'Judge B' }))).toBe('Judge B');
  });

  it('returns dash when none', () => {
    expect(getCaseJudge(makeCase())).toBe('—');
  });
});

describe('getCaseSummary', () => {
  it('returns summary when available', () => {
    expect(getCaseSummary(makeCase({ summary: 'A short summary' }))).toBe(
      'A short summary'
    );
  });

  it('returns default text when empty', () => {
    expect(getCaseSummary(makeCase())).toBe(
      'Open the case to view the full judgment details.'
    );
  });
});

describe('getCaseTags', () => {
  it('emits one tag per dimension (category, legal_domain, outcome)', () => {
    expect(
      getCaseTags(
        makeCase({
          category: 'Judgment',
          legal_domain: 'Civil',
          outcome: 'Allowed',
        })
      )
    ).toEqual([
      { label: 'Judgment', dimension: 'category' },
      { label: 'Civil', dimension: 'legal_domain' },
      { label: 'Allowed', dimension: 'outcome' },
    ]);
  });

  it('skips dimensions with no value', () => {
    expect(getCaseTags(makeCase({ legal_domain: 'Criminal' }))).toEqual([
      { label: 'Criminal', dimension: 'legal_domain' },
    ]);
  });

  it('skips outcome when it is a long judgment paragraph', () => {
    const longOutcome =
      'Accordingly, the instant application is hereby dismissed, and its costs shall devolve to the applicant.';
    expect(
      getCaseTags(makeCase({ category: 'Ruling', outcome: longOutcome }))
    ).toEqual([{ label: 'Ruling', dimension: 'category' }]);
  });

  it('keeps short categorical outcome labels', () => {
    expect(getCaseTags(makeCase({ outcome: 'Acquitted' }))).toEqual([
      { label: 'Acquitted', dimension: 'outcome' },
    ]);
  });

  it('does not merge equal values across different dimensions', () => {
    expect(
      getCaseTags(makeCase({ category: 'Civil', legal_domain: 'Civil' }))
    ).toEqual([
      { label: 'Civil', dimension: 'category' },
      { label: 'Civil', dimension: 'legal_domain' },
    ]);
  });
});

describe('getCaseContent', () => {
  it('returns content when available', () => {
    expect(getCaseContent(makeCase({ content: 'Full text here' }))).toBe(
      'Full text here'
    );
  });

  it('returns empty string as fallback', () => {
    expect(getCaseContent(makeCase())).toBe('');
  });
});

describe('findFacetMatch', () => {
  const facets = [
    { value: 'Criminal Appeal', count: 10 },
    { value: 'Civil Order', count: 5 },
  ];

  it('matches keyword case-insensitively', () => {
    expect(findFacetMatch(facets, ['appeal'])).toEqual({
      value: 'Criminal Appeal',
      count: 10,
    });
  });

  it('returns undefined when no match', () => {
    expect(findFacetMatch(facets, ['tax'])).toBeUndefined();
  });
});
