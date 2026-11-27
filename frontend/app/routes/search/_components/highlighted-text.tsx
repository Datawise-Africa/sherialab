/**
 * Renders a Postgres `ts_headline` string, which marks matched words with
 * `<mark>…</mark>`.
 *
 * The string is *parsed*, not injected. `ts_headline` does not escape the text
 * it wraps, so a judgment containing `<script>` would come back with that tag
 * intact — piping this through `dangerouslySetInnerHTML` would turn every case
 * in the corpus into a potential injection vector. Splitting on the marker and
 * emitting React nodes means the surrounding text can only ever be text, and
 * `<mark>` is the one element that can appear.
 *
 * `mark` is also the semantically correct element: screen readers announce it
 * as marked or highlighted text, which is exactly what it is.
 */

import type { ReactNode } from 'react';

const MARK_PATTERN = /<mark>([\s\S]*?)<\/mark>/g;

const MARK_CLASS =
  'rounded-[3px] bg-gold-200 px-0.5 font-medium text-brand-950';

/** Regex-escape a user-typed term before building a matcher from it. */
const escapeTerm = (term: string) =>
  term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

export function renderHighlighted(value: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  let cursor = 0;
  let match: RegExpExecArray | null;

  // `exec` in a loop needs a fresh lastIndex — the regex is module-level and
  // stateful because of the /g flag.
  MARK_PATTERN.lastIndex = 0;

  while ((match = MARK_PATTERN.exec(value)) !== null) {
    if (match.index > cursor) {
      nodes.push(value.slice(cursor, match.index));
    }
    nodes.push(
      <mark key={`${match.index}-${match[1]}`} className={MARK_CLASS}>
        {match[1]}
      </mark>
    );
    cursor = match.index + match[0].length;
  }

  if (cursor < value.length) {
    nodes.push(value.slice(cursor));
  }

  return nodes;
}

export function HighlightedText({
  value,
  fallback,
  className,
}: Readonly<{
  /** A `ts_headline` string, or null when the server found nothing to mark. */
  value?: string | null;
  /** Shown when there is no highlight — the ordinary title or summary. */
  fallback?: ReactNode;
  className?: string;
}>) {
  if (!value) {
    return <>{fallback ?? null}</>;
  }
  return <span className={className}>{renderHighlighted(value)}</span>;
}

/**
 * Client-side term marking, for the fields the server does not excerpt.
 *
 * The server marks two things: the case title, and one passage from wherever
 * the match was found. Everything else on a card — the citation, court, bench,
 * parties, summary — is plain text, so searching "Mohammed" left his name
 * unmarked in most of the places it actually appears. This closes that gap
 * without asking the API for a headline over every column.
 *
 * Matching is literal and case-insensitive, where Postgres matches stems. A
 * search for "determine" will therefore mark "determine" here but not
 * "determining", which the server would have found. That asymmetry is
 * acceptable for names — the case this exists to serve — and marking too little
 * is much better than marking the wrong words.
 */
export function markTerms(text: string, terms: string[]): ReactNode[] {
  const usable = terms.map((term) => term.trim()).filter(Boolean);
  if (usable.length === 0) return [text];

  // One alternation, so overlapping terms cannot double-wrap each other and the
  // string is walked once regardless of how many words were typed.
  const pattern = new RegExp(`(${usable.map(escapeTerm).join('|')})`, 'gi');
  const pieces = text.split(pattern);

  return pieces.map((piece, index) =>
    // split() with one capture group puts the matches at every odd index.
    index % 2 === 1 ? (
      <mark key={`${index}-${piece}`} className={MARK_CLASS}>
        {piece}
      </mark>
    ) : (
      piece
    )
  );
}

export function MarkedText({
  text,
  terms,
}: Readonly<{ text?: string | null; terms: string[] }>) {
  if (!text) return null;
  if (terms.length === 0) return <>{text}</>;
  return <>{markTerms(text, terms)}</>;
}

/**
 * Response fields that exist to drive highlighting, not to be read.
 *
 * Both the drawer and the expanded card dump every key on the case object, so
 * without this the user is shown a "Name Highlight" row containing literal
 * `<mark>` tags.
 */
export const SEARCH_ONLY_FIELDS = new Set([
  'highlight',
  'name_highlight',
  'matched_in',
]);
