/**
 * Chat titles from a person's first question.
 *
 * Every thread used to be "New Chat", so the history list was a column of
 * identical rows. Using the whole question instead gives a sentence that
 * truncates halfway through its filler ("Hi, can you please tell me wh…").
 * This keeps the words that say what the chat is about — "What are the
 * requirements for filing a divorce in Kenya?" becomes "Requirements for
 * Filing Divorce in Kenya".
 *
 * A heuristic, not a summary: it runs the moment Enter is pressed, before any
 * answer exists, and the person can rename the chat if it misses.
 */

import { stripMarkdown } from './text';

export const DEFAULT_CHAT_TITLE = 'New Chat';

/** Content words kept in a title; connectives between them do not count. */
const MAX_CONTENT_WORDS = 6;
const MAX_TITLE_LENGTH = 60;

/**
 * Openers that frame a question without saying what it is about. Stripped
 * repeatedly from the start, so "Hi, please can you tell me about" all goes.
 */
const LEADING_FILLER = new RegExp(
  String.raw`^(?:${[
    'hi',
    'hello',
    'hey',
    'good (?:morning|afternoon|evening)',
    'dear sheria',
    'sheria',
    'please',
    'kindly',
    'so',
    'ok(?:ay)?',
    'i (?:want|would like|need|wish) to (?:know|understand|learn|ask)(?: about)?',
    'i (?:have|had) a question(?: about)?',
    'i need (?:help|advice|information)(?: with| on| about)?',
    'help me (?:understand|with)',
    '(?:can|could|would|will) you(?: please)?(?: (?:tell|explain to|show) me| explain| describe| help me(?: understand)?| clarify)?(?: about)?',
    'tell me(?: more)?(?: about)?',
    'explain(?: to me)?',
    'describe',
    "what(?:'s| is| are| was| were| does| do| did| should| would| can| could)?",
    "how(?:'s| is| are| does| do| did| can| could| should| would| long| much| many)?",
    'why(?: is| are| does| do| did| would| should)?',
    'when(?: is| are| does| do| did| can| should)?',
    'where(?: is| are| does| do| can| should)?',
    'which(?: is| are)?',
    "who(?:'s| is| are| can| should)?",
    'is(?: it)?',
    'are(?: there)?',
    'does',
    'do',
    'did',
    'can',
    'could',
    'should',
    'would',
    'will',
  ].join('|')})\b[\s,.:;!?-]*`,
  'i'
);

/** Words dropped anywhere — they carry grammar, not topic. */
const DROPPED_WORDS = new Set([
  'a',
  'an',
  'the',
  'i',
  'me',
  'my',
  'mine',
  'we',
  'us',
  'our',
  'you',
  'your',
  'it',
  'its',
  'this',
  'that',
  'these',
  'those',
  'there',
  'please',
  'kindly',
  'just',
  'really',
  'actually',
  'basically',
  'say',
  'says',
  'mean',
  'means',
  'exactly',
  'some',
  'any',
  'is',
  'are',
  'was',
  'were',
  'be',
  'been',
  'am',
  'do',
  'does',
  'did',
  'can',
  'could',
  'should',
  'would',
  'will',
  'shall',
  'may',
  'might',
  'must',
  'have',
  'has',
  'had',
]);

/**
 * Kept between content words so the title still reads as a phrase, but never
 * counted, never allowed to start or end it, and lower-cased in title case.
 */
const CONNECTIVES = new Set([
  'of',
  'for',
  'in',
  'on',
  'to',
  'and',
  'or',
  'vs',
  'versus',
  'by',
  'with',
  'without',
  'under',
  'against',
  'after',
  'before',
  'about',
  'from',
  'at',
  'into',
  'between',
]);

const toTitleWord = (word: string, isFirst: boolean): string => {
  const lower = word.toLowerCase();
  if (!isFirst && CONNECTIVES.has(lower)) return lower;
  // Acronyms and mixed case ("KRA", "LSK", "eCitizen") are already deliberate.
  if (word !== lower) return word;
  return word.charAt(0).toUpperCase() + word.slice(1);
};

const trimConnectives = (words: string[]): string[] => {
  let start = 0;
  let end = words.length;
  while (start < end && CONNECTIVES.has(words[start].toLowerCase())) start++;
  while (end > start && CONNECTIVES.has(words[end - 1].toLowerCase())) end--;
  return words.slice(start, end);
};

/** The first `count` words of `text`, for when nothing topical is left. */
const leadingWords = (text: string, count: number): string[] =>
  text.split(/\s+/).filter(Boolean).slice(0, count);

/**
 * A short title naming what a question is about.
 *
 * Falls back to the question's opening words when every word is filler
 * ("Hi, how are you?"), and to "New Chat" when there is nothing at all.
 */
export function generateChatTitle(question: string): string {
  const plain = stripMarkdown(question)
    // Links and emails say nothing a title can use.
    .replace(/https?:\/\/\S+|\S+@\S+\.\S+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  if (!plain) return DEFAULT_CHAT_TITLE;

  // Only the first sentence: a follow-up clause is detail, not topic.
  const firstSentence = plain.split(/(?<=[.?!])\s+/)[0] ?? plain;

  let body = firstSentence;
  for (let previous = ''; previous !== body; ) {
    previous = body;
    body = body.replace(LEADING_FILLER, '');
  }

  const tokens = body
    // Keep apostrophes, hyphens, slashes and dots inside words ("land-use",
    // "s.45"), but not the punctuation around them.
    .split(/[\s,;:!?()"“”[\]{}]+/)
    .map((token) => token.replace(/^[.'’-]+|[.'’-]+$/g, ''))
    .filter(Boolean);

  const picked: string[] = [];
  let contentWords = 0;
  for (const token of tokens) {
    const lower = token.toLowerCase();
    if (DROPPED_WORDS.has(lower)) continue;
    if (CONNECTIVES.has(lower)) {
      // Collapse runs like "in and of" to the last connective.
      if (picked.length && CONNECTIVES.has(picked.at(-1)!.toLowerCase())) {
        picked[picked.length - 1] = token;
      } else {
        picked.push(token);
      }
      continue;
    }
    if (contentWords === MAX_CONTENT_WORDS) break;
    picked.push(token);
    contentWords++;
  }

  let words = trimConnectives(picked);
  if (!words.length) words = leadingWords(firstSentence, 5);

  let title = '';
  for (const word of words) {
    const next = title
      ? `${title} ${toTitleWord(word, false)}`
      : toTitleWord(word, true);
    if (next.length > MAX_TITLE_LENGTH) break;
    title = next;
  }

  // One very long token (a pasted citation, say) can exceed the limit alone.
  if (!title) title = words[0].slice(0, MAX_TITLE_LENGTH);

  title = trimConnectives(title.split(' ')).join(' ') || title;
  return title.replace(/[.?!,;:]+$/, '') || DEFAULT_CHAT_TITLE;
}

/** True for a title nobody has chosen yet — auto-naming may replace it. */
export const isDefaultChatTitle = (title: string | null | undefined): boolean =>
  !title?.trim() ||
  title.trim().toLowerCase() === DEFAULT_CHAT_TITLE.toLowerCase();
