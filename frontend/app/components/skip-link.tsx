/**
 * "Skip to content" — the first thing Tab reaches on every page.
 *
 * Without it, a keyboard or screen-reader user walked the logo and every
 * navigation item before reaching the page itself, on every navigation (G9).
 * Hidden until focused, so it costs nothing visually.
 */
export function SkipLink() {
  return (
    <a
      href="#main"
      className="sr-only rounded-md bg-brand-900 px-4 py-2 text-sm font-medium text-brand-50 focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-[200]"
    >
      Skip to content
    </a>
  );
}
