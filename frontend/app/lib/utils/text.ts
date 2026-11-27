/**
 * Generic text formatting and sanitization utilities.
 */

/** Convert `snake_case` keys to `Title Case`. */
export const formatLabel = (key: string): string =>
  key.replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase());

/** Render a field value as a display string, with fallback for empty values. */
export const formatFieldValue = (value: unknown): string => {
  if (value === null || value === undefined || value === '') return '—';
  if (Array.isArray(value)) return value.join(', ');
  if (typeof value === 'object') return JSON.stringify(value, null, 2);
  return String(value);
};

/** Escape HTML special characters to prevent XSS in generated markup. */
export const escapeHtml = (text: string): string =>
  text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');

/** Return true if the URL uses http: or https: protocol. */
export const isSafeUrl = (url: string): boolean => {
  try {
    const { protocol } = new URL(url);
    return protocol === 'http:' || protocol === 'https:';
  } catch {
    return false;
  }
};

/** Return the first non-empty value from a list, converting numbers to strings. */
export const pickText = (
  ...values: Array<string | number | null | undefined>
): string => {
  const value = values.find((entry) =>
    typeof entry === 'string'
      ? entry.trim().length > 0
      : entry !== null && entry !== undefined
  );
  return typeof value === 'number' ? String(value) : value?.trim() || '';
};

/** Deduplicate strings case-insensitively, preserving original casing of the first occurrence. */
export const dedupeTextValues = (values: string[]): string[] => {
  const seen = new Set<string>();
  const result: string[] = [];

  values.forEach((rawValue) => {
    const value = rawValue?.trim();
    if (!value) return;
    const normalized = value.toLowerCase();
    if (seen.has(normalized)) return;
    seen.add(normalized);
    result.push(value);
  });

  return result;
};

/**
 * Flatten markdown to plain text for a one-line preview.
 *
 * The chat-log table renders the model's raw answer, so previews arrived as
 * `## Requirements ... **Article 47 – Fair Administrative Action**` — the
 * syntax is noise in a 60-character cell. This strips the marks a preview can
 * hit rather than parsing markdown: rendering one in a table cell would bring
 * headings and lists into a row that has to stay one line tall.
 */
export const stripMarkdown = (text: string): string =>
  text
    // fenced blocks first, so their content does not survive as stray text
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`([^`]+)`/g, '$1')
    // images before links — an image is a link with a leading !
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/^\s{0,3}#{1,6}\s+/gm, '')
    .replace(/^\s{0,3}>\s?/gm, '')
    .replace(/^\s*[-*+]\s+/gm, '')
    .replace(/^\s*\d+\.\s+/gm, '')
    .replace(/(\*\*\*|___)(.+?)\1/g, '$2')
    .replace(/(\*\*|__)(.+?)\1/g, '$2')
    .replace(/(\*|_)(.+?)\1/g, '$2')
    .replace(/~~(.+?)~~/g, '$1')
    .replace(/^\s*([-*_]\s*){3,}$/gm, ' ')
    .replace(/\s+/g, ' ')
    .trim();

/** Normalize a case ID (string | number) to string for consistent keying. */
export const normalizeCaseId = (id: string | number): string => String(id);

/**
 * Up to two initials from a display name.
 *
 * Directory cards fell back to the same grey person glyph for every advocate
 * without a photo — five identical placeholders down the page, telling the
 * reader nothing (PS10). Initials at least distinguish the rows and read as a
 * person rather than as a missing image.
 *
 * Titles ("Adv.", "Dr.") are dropped so "Dr. Asha Njeri" is AN, not DA.
 */
const NAME_TITLES = new Set(['adv', 'dr', 'mr', 'mrs', 'ms', 'prof', 'hon']);

export const getInitials = (name: string): string =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .filter((part) => !NAME_TITLES.has(part.replace(/\./g, '').toLowerCase()))
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
