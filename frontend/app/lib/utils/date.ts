/**
 * Dates, written the way Kenya reads them.
 *
 * `<input type="date">` renders in the *browser's* locale, not the page's, so
 * the same admin filter shows `mm/dd/yyyy` on one machine and `dd/mm/yyyy` on
 * the next — and `03/04` means two different days depending on who is looking.
 * Every date the product displays goes through `formatDate`, which spells the
 * month out and removes the ambiguity entirely.
 *
 * The API speaks ISO (`yyyy-mm-dd`). Parsing that with `new Date(value)` reads
 * it as UTC midnight, which lands on the previous day for anyone west of
 * Greenwich; these two helpers stay in local time on the way in and out.
 */

const dateFormatter = new Intl.DateTimeFormat('en-KE', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
});

export function formatDate(value: string | number | Date): string {
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? '' : dateFormatter.format(date);
}

const dateTimeFormatter = new Intl.DateTimeFormat('en-KE', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
});

/**
 * A date with a time — `27 Aug 2026, 02:32`.
 *
 * The same shape as `formatDate` plus the clock, so a table of timestamps and
 * a card of dates read as one product. Admin had two formats side by side
 * (`27 Aug 2026` on queue cards, `Aug 27, 2026, 02:32 AM` in the chat log),
 * and one of them was locale-dependent — `toLocaleString(undefined, …)` renders
 * in whatever the browser is set to (PS12).
 */
export function formatDateTime(value: string | number | Date | null): string {
  if (value === null) return '—';
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? '—' : dateTimeFormatter.format(date);
}

/** `yyyy-mm-dd` (or anything falsy) to a local-midnight Date. */
export function parseISODate(value?: string | null): Date | undefined {
  if (!value) return undefined;
  const [year, month, day] = value.split('-').map(Number);
  if (!year || !month || !day) return undefined;
  const date = new Date(year, month - 1, day);
  return Number.isNaN(date.getTime()) ? undefined : date;
}

/** A Date back to `yyyy-mm-dd`, using its local — not UTC — calendar day. */
export function toISODate(date: Date): string {
  const pad = (part: number) => String(part).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

const timeFormatter = new Intl.DateTimeFormat('en-KE', {
  hour: '2-digit',
  minute: '2-digit',
});

/** Clock time — `02:36 pm`. Used inside a thread, under a day divider. */
export function formatTime(value: string | number | Date): string {
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? '' : timeFormatter.format(date);
}

/**
 * `just now` / `5m ago` / `3h ago` / `2d ago`, then a calendar date.
 *
 * A list of conversations is read by recency, so relative is the right unit
 * there; a thread is read in order, so a clock is right inside it. The two were
 * built separately and disagreed on more than that — different locales and a
 * clock with no am/pm (PS14). Both now come from here, and every relative label
 * carries the full timestamp in its `title`.
 */
export function formatRelative(value: string | number | Date | null): string {
  if (!value) return '';
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return '';

  const minutes = Math.round((Date.now() - date.getTime()) / 60000);
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${minutes}m ago`;
  if (minutes < 60 * 24) return `${Math.round(minutes / 60)}h ago`;
  if (minutes < 60 * 24 * 7) return `${Math.round(minutes / (60 * 24))}d ago`;
  return formatDate(date);
}
