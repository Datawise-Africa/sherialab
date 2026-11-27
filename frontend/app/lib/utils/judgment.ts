/**
 * Recovering the structure of a judgment from its text.
 *
 * The source stores rulings with each numbering marker on its own line:
 *
 *     1.
 *     UPon perusing the Notice of Motion dated 17th February 2026 …
 *     a.
 *     The applicant be granted leave to change representation …
 *
 * Rendered as plain text that reads as a wall with orphaned "1." and "a."
 * floating between paragraphs — the shape of the ruling, which is most of how
 * a lawyer navigates it, is lost (CD1). This pairs each marker with the
 * paragraph it introduces so the page can indent the sub-points under their
 * parent.
 *
 * Deliberately not a general outline parser: it recognises the two levels this
 * corpus actually uses and leaves anything else as an unmarked paragraph,
 * because inventing hierarchy that is not in the source would misrepresent a
 * court's reasoning.
 */

export interface JudgmentBlock {
  /** `1.`, `a.`, `iv.` — absent for text that precedes any marker. */
  marker?: string;
  text: string;
  /** 1 for numbered points, 2 for the lettered/roman sub-points under them. */
  level: 1 | 2;
}

/** A line that is *only* a marker: `1.`, `12.`, `a.`, `(b)`, `iv.` */
const MARKER_ONLY = /^\(?([0-9]{1,3}|[ivxlcdm]{1,7}|[a-z])\)?[.)]?$/i;

const isNumeric = (marker: string) => /^[0-9]+$/.test(marker);

export function parseJudgment(
  text: string | null | undefined
): JudgmentBlock[] {
  if (!text || !text.trim()) return [];

  const blocks: JudgmentBlock[] = [];
  let current: JudgmentBlock | null = null;

  for (const raw of text.split('\n')) {
    const line = raw.trim();

    if (!line) {
      // A blank line ends the current paragraph without starting a new item;
      // the next text belongs to the same point unless a marker says otherwise.
      continue;
    }

    const match = MARKER_ONLY.exec(line);
    if (match) {
      const token = match[1];
      current = {
        marker: line.replace(/[()]/g, '').replace(/[.)]$/, '') + '.',
        text: '',
        level: isNumeric(token) ? 1 : 2,
      };
      blocks.push(current);
      continue;
    }

    if (!current) {
      current = { text: line, level: 1 };
      blocks.push(current);
      continue;
    }

    current.text = current.text ? `${current.text} ${line}` : line;
  }

  // A marker with nothing after it carries no meaning on screen.
  return blocks.filter((block) => block.text.length > 0);
}
