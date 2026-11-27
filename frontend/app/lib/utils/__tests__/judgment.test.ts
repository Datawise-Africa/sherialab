import { describe, expect, it } from 'vitest';

import { parseJudgment } from '~/lib/utils/judgment';

/** The real shape from the corpus: markers alone on their own line. */
const ruling = `1.
UPon perusing the Notice of Motion dated 17th February 2026 under Articles 23(3)
and 47 of the Constitution seeking orders that: -
a.
The applicant be granted leave to change representation.
b.
This Honourable Court be pleased to review the Ruling delivered on 14th November.
2.
Upon considering the submissions, the court finds as follows.`;

describe('parseJudgment', () => {
  it('pairs each marker with the paragraph it introduces', () => {
    const blocks = parseJudgment(ruling);
    expect(blocks.map((b) => b.marker)).toEqual(['1.', 'a.', 'b.', '2.']);
    expect(blocks[1].text).toBe(
      'The applicant be granted leave to change representation.'
    );
  });

  it('puts lettered points a level below numbered ones', () => {
    expect(parseJudgment(ruling).map((b) => b.level)).toEqual([1, 2, 2, 1]);
  });

  it('joins a paragraph that wrapped across source lines', () => {
    // The source wraps mid-sentence; rejoining is what stops the ruling
    // rendering as ragged half-lines.
    expect(parseJudgment(ruling)[0].text).toContain(
      'Articles 23(3) and 47 of the Constitution'
    );
  });

  it('keeps text that appears before any marker', () => {
    const blocks = parseJudgment(
      'A preamble with no number.\n1.\nThe first point.'
    );
    expect(blocks[0]).toEqual({
      text: 'A preamble with no number.',
      level: 1,
    });
  });

  it('drops a marker with nothing after it', () => {
    // A trailing "3." with no paragraph is noise on screen, not a point.
    expect(parseJudgment('1.\nA point.\n3.')).toHaveLength(1);
  });

  it('does not invent structure for a plain paragraph', () => {
    const blocks = parseJudgment('Just one paragraph of reasoning.');
    expect(blocks).toEqual([
      { text: 'Just one paragraph of reasoning.', level: 1 },
    ]);
  });

  it('returns nothing for empty input', () => {
    expect(parseJudgment('')).toEqual([]);
    expect(parseJudgment(null)).toEqual([]);
  });
});
