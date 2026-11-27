/**
 * The in-app footer: one line, not five columns.
 *
 * Signed-in surfaces do not need the marketing footer — a person already in
 * the product is not looking for "Browse advocates" under a conversation
 * thread. What they may still need is the legal disclaimer and the policy
 * links, so that is all this carries. The full footer stays on public pages.
 */

import { href, Link } from 'react-router';

export function UtilityBar() {
  return (
    <footer className="border-t border-brand-900/10 px-4 py-4 sm:px-6">
      <div className="flex flex-col gap-2 text-xs text-brand-900/70 sm:flex-row sm:items-center sm:justify-between">
        <p className="max-w-2xl leading-relaxed">
          AI-assisted legal information for research and general guidance only.
          Not a substitute for advice from a qualified advocate.
        </p>
        {/* Only Privacy: there is no Terms of Service document yet. Add the
            link here, and the clause back to the register screen, once one
            is written. */}
        <div className="flex shrink-0 items-center gap-3">
          <Link to={href('/privacy')} className="hover:text-brand-950">
            Privacy
          </Link>
        </div>
      </div>
    </footer>
  );
}
