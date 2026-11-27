import React from 'react';
import { href, Link } from 'react-router';
import { useFeatures } from '~/lib/features';

/** Footer link with the gold underline-on-hover treatment. */
const FooterLink: React.FC<{ to: string; label: string }> = ({ to, label }) => (
  <li>
    <Link
      to={to}
      className="group inline-block text-sm text-brand-100/70 transition-colors duration-300 hover:text-brand-50"
    >
      <span className="relative">
        {label}
        <span className="absolute -bottom-1 left-0 h-px w-0 bg-gold-400 transition-[width] duration-300 group-hover:w-full"></span>
      </span>
    </Link>
  </li>
);

type FooterColumn = {
  heading: string;
  links: Array<{ to: string; label: string; marketplace?: true }>;
  /** Dropped from the footer while the marketplace is unreleased. */
  marketplace?: true;
};

const ALL_COLUMNS: FooterColumn[] = [
  {
    heading: 'Platform',
    links: [
      { to: '/chatbot', label: 'AI Legal Assistant' },
      { to: '/search', label: 'Case Law Search' },
      { to: '/constitution', label: 'Constitution of Kenya' },
      // `/dashboard` is the marketplace request dashboard, not a research one.
      { to: '/dashboard', label: 'Research Dashboard', marketplace: true },
    ],
  },
  {
    heading: 'Legal Marketplace',
    marketplace: true,
    links: [
      { to: '/find-legal-help', label: 'Find a lawyer or firm' },
      { to: '/lawyers', label: 'Browse advocates' },
      { to: '/firms', label: 'Browse law firms' },
      { to: '/dashboard/client', label: 'My legal dashboard' },
      { to: '/join-marketplace', label: 'Join as a professional' },
      { to: '/dashboard/lawyer', label: 'Advocate dashboard' },
    ],
  },
  {
    heading: 'Explore',
    links: [
      { to: '/#how-it-works', label: 'How Sheria Lab works' },
      { to: '/search', label: 'Recent judgments' },
      { to: '/search', label: 'Browse by legal domain' },
      { to: '/constitution', label: 'The Bill of Rights' },
    ],
  },
  {
    heading: 'Account',
    links: [
      { to: '/login', label: 'Sign In' },
      { to: '/register', label: 'Create Account' },
      { to: '/profile', label: 'Saved Cases & Profile' },
    ],
  },
];

function visibleColumns(marketplace: boolean) {
  return ALL_COLUMNS.filter((column) => marketplace || !column.marketplace).map(
    (column) => ({
      ...column,
      links: column.links.filter((link) => marketplace || !link.marketplace),
    })
  );
}

// Tailwind needs the class to exist as a literal, so the count maps to a
// spelled-out class rather than being interpolated. Brand spans 2 columns.
const GRID_BY_COLUMN_COUNT: Record<number, string> = {
  3: 'md:grid-cols-5',
  4: 'md:grid-cols-6',
};

const Footer: React.FC = () => {
  const { marketplace } = useFeatures();
  const columns = visibleColumns(marketplace);

  return (
    <footer className="border-t border-brand-200/10 bg-brand-950 text-brand-100/70">
      <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        {/* Main Footer Content */}
        {/* Brand spans 2, so the column count must be 2 + columns.length. */}
        <div
          className={`mb-12 grid grid-cols-1 gap-12 sm:grid-cols-2 lg:gap-8 ${
            GRID_BY_COLUMN_COUNT[columns.length] ?? 'md:grid-cols-6'
          }`}
        >
          {/* Brand Section */}
          <div className="space-y-4 md:col-span-2">
            <img
              src="/logo-full.png"
              alt="Sheria Lab — Legal Research"
              className="h-16 w-auto rounded-lg"
            />
            <p className="max-w-sm text-sm leading-relaxed text-brand-100/70">
              AI legal research for Kenya — every answer grounded in decided
              cases and the Constitution, with the citations shown.
            </p>
            <p className="text-xs text-brand-100/70">
              A product of{' '}
              <span className="font-medium text-gold-300/80">
                Datawise Africa
              </span>
            </p>
            <div className="mt-6 h-px w-12 bg-gold-400/40"></div>
          </div>

          {columns.map((column) => (
            <div key={column.heading}>
              <h3 className="mb-6 text-sm font-semibold uppercase tracking-wider text-brand-50">
                {column.heading}
              </h3>
              <ul className="space-y-4">
                {column.links.map((link) => (
                  <FooterLink
                    key={`${column.heading}-${link.label}`}
                    to={link.to}
                    label={link.label}
                  />
                ))}
              </ul>
            </div>
          ))}
        </div>

        {/* Bottom Bar */}
        <div className="space-y-3 border-t border-brand-200/10 pt-8">
          <p className="max-w-3xl text-xs leading-relaxed text-brand-100/70">
            Sheria Lab provides AI-assisted legal information for research and
            general guidance only. It is not a substitute for advice from a
            qualified advocate, and no advocate–client relationship is created
            by using it.
          </p>
          <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-brand-100/70">
              <p>© 2026 Sheria Lab · Datawise Africa. All rights reserved.</p>
              <span className="hidden text-brand-100/25 md:inline">·</span>
              <Link
                to={href('/privacy')}
                className="text-brand-100/70 transition-colors duration-300 hover:text-brand-50"
              >
                Privacy Policy
              </Link>
            </div>
          </div>
        </div>
      </div>
    </footer>
  );
};

export default Footer;
