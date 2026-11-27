/**
 * The advocate's practice tabs.
 *
 * Overview is the live dashboard that already existed. The rest are the
 * practice-management surfaces — profile, documents, clients, cases — declared
 * here now so the shape of the dashboard is settled and each page can be built
 * against a fixed home, rather than the navigation being redesigned every time
 * one lands.
 *
 * A tab whose page does not exist yet says so plainly instead of rendering an
 * empty shell. "Coming soon" that looks like a broken page is worse than an
 * honest placeholder — an advocate cannot tell the difference between a
 * feature that is unbuilt and one that is failing.
 */

import type { ReactNode } from 'react';
import { Link, useSearchParams } from 'react-router';
import {
  CalendarClock,
  FileText,
  FolderOpen,
  LayoutDashboard,
  UserRound,
  Users,
} from 'lucide-react';

import { Card, CardContent } from '~/components/ui/card';
import { cn } from '~/lib/utils';

export type PracticeTabKey =
  | 'overview'
  | 'profile'
  | 'documents'
  | 'clients'
  | 'cases';

type TabDef = {
  key: PracticeTabKey;
  label: string;
  icon: typeof LayoutDashboard;
  /** What the page will hold, shown while it is unbuilt. */
  blurb: string;
  built: boolean;
};

export const PRACTICE_TABS: TabDef[] = [
  {
    key: 'overview',
    label: 'Overview',
    icon: LayoutDashboard,
    blurb: 'Requests, messages and profile status.',
    built: true,
  },
  {
    key: 'profile',
    label: 'Profile',
    icon: UserRound,
    blurb:
      'Your registered name, practising number and practice areas — verified at approval, so an administrator changes these for you. Biography, photo, languages and location stay yours to edit.',
    built: false,
  },
  {
    key: 'documents',
    label: 'Documents',
    icon: FileText,
    blurb:
      'Upload and organise matter documents. Files are private to you and the client on the matter, never published on your profile.',
    built: false,
  },
  {
    key: 'clients',
    label: 'Clients',
    icon: Users,
    blurb:
      'Everyone who has engaged you through the marketplace, and the contacts you add yourself.',
    built: false,
  },
  {
    key: 'cases',
    label: 'Cases',
    icon: FolderOpen,
    blurb:
      'Record matters, track their stage, and keep deadlines and hearing dates in one place.',
    built: false,
  },
];

/** `?tab=` keeps a tab linkable and survives a refresh. */
export function usePracticeTab(): PracticeTabKey {
  const [params] = useSearchParams();
  const requested = params.get('tab');
  const match = PRACTICE_TABS.find((t) => t.key === requested);
  return match ? match.key : 'overview';
}

/**
 * The firm's tabs. Same keys as the advocate's so `?tab=` behaves identically,
 * with wording that fits a practice rather than an individual.
 */
export const FIRM_TABS: TabDef[] = [
  {
    key: 'overview',
    label: 'Overview',
    icon: LayoutDashboard,
    blurb: 'Requests, messages and firm status.',
    built: true,
  },
  {
    key: 'profile',
    label: 'Firm profile',
    icon: UserRound,
    blurb:
      'Registered name, KRA PIN and practice areas are verified and admin-maintained. Trading name, description, contact details and the team listing are yours.',
    built: true,
  },
  {
    key: 'documents',
    label: 'Documents',
    icon: FileText,
    blurb:
      'Matter documents for the firm. Private to the firm and the client on the matter, never published on the profile.',
    built: false,
  },
  {
    key: 'clients',
    label: 'Clients',
    icon: Users,
    blurb:
      'Everyone who has engaged the firm through the marketplace, and the contacts you add yourself.',
    built: false,
  },
  {
    key: 'cases',
    label: 'Cases',
    icon: FolderOpen,
    blurb:
      'Record matters, assign them within the firm, and keep deadlines and hearing dates in one place.',
    built: false,
  },
];

export function PracticeTabs({
  active,
  tabs = PRACTICE_TABS,
}: Readonly<{ active: PracticeTabKey; tabs?: TabDef[] }>) {
  return (
    <nav
      aria-label="Practice sections"
      className="mb-6 flex gap-1 overflow-x-auto border-b border-brand-800/10"
    >
      {tabs.map((tab) => {
        const Icon = tab.icon;
        const isActive = tab.key === active;
        return (
          <Link
            key={tab.key}
            to={tab.key === 'overview' ? '?' : `?tab=${tab.key}`}
            aria-current={isActive ? 'page' : undefined}
            className={cn(
              'flex shrink-0 items-center gap-1.5 border-b-2 px-3 py-2.5 text-sm transition-colors',
              isActive
                ? 'border-brand-700 font-medium text-brand-950'
                : 'border-transparent text-brand-900/65 hover:border-brand-800/20 hover:text-brand-900'
            )}
          >
            <Icon className="h-4 w-4" aria-hidden />
            {tab.label}
            {/* `built` already existed and only the placeholder read it, so
                three of five tabs looked identical to working ones until you
                clicked them. Say so on the tab itself. */}
            {!tab.built && (
              <span className="rounded-full bg-brand-100 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-brand-800">
                Soon
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );
}

/** Honest placeholder for a section that has not been built yet. */
export function TabPlaceholder({
  tab,
  children,
  tabs = PRACTICE_TABS,
}: Readonly<{
  tab: PracticeTabKey;
  children?: ReactNode;
  tabs?: TabDef[];
}>) {
  const def = tabs.find((t) => t.key === tab);
  if (!def) return null;
  const Icon = def.icon;

  return (
    <Card className="border-dashed border-brand-800/15">
      <CardContent className="flex flex-col items-center gap-3 p-12 text-center">
        <Icon className="h-8 w-8 text-brand-900/25" aria-hidden />
        <div>
          <p className="font-medium text-brand-950">{def.label}</p>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-brand-900/65">
            {def.blurb}
          </p>
        </div>
        <p className="mt-1 inline-flex items-center gap-1.5 rounded-full bg-brand-100 px-3 py-1 text-xs font-medium text-brand-800">
          <CalendarClock className="h-3.5 w-3.5" aria-hidden />
          Not built yet
        </p>
        {children}
      </CardContent>
    </Card>
  );
}
