/**
 * The signed-in navigation, grouped by concern.
 *
 * One list, read by both the sidebar rail and the mobile sheet. Sections are
 * built from the account's role and a section with no items never renders —
 * that is the whole point: an advocate-only destination is not a link a client
 * sees greyed out, it is a section that does not exist for them.
 *
 * Roles are exclusive, and this is where that becomes visible. A client sends
 * requests and reviews the advocate who answered; an advocate answers the
 * requests addressed to them and never sends one; a firm does the same for the
 * firm; an administrator oversees all of it and takes part in none of it, so
 * their nav is the admin section and nothing else. Nobody switches hats,
 * because nobody has two.
 */

import {
  BookOpen,
  ClipboardCheck,
  Flag,
  Home,
  Inbox,
  Landmark,
  LayoutDashboard,
  MessageCircle,
  MessageSquareText,
  MessagesSquare,
  Scale,
  ScrollText,
  Send,
  ShieldCheck,
  Star,
  type LucideIcon,
} from 'lucide-react';
import { href } from 'react-router';

import type { AccountRole } from '~/features/auth';

export type NavItem = {
  to: string;
  label: string;
  icon: LucideIcon;
  /** Match child routes too — `/marketplace/requests/:id` still lights the parent. */
  prefix?: boolean;
};

export type NavSection = {
  /** Rendered as the small caps label above the group. */
  label: string;
  items: NavItem[];
};

type NavInput = Pick<
  AccountRole,
  'accountType' | 'isProfessional' | 'isRoleKnown' | 'dashboardPath'
> & {
  isSuperuser: boolean;
  /** Resolved per request by the root loader, not baked into the bundle. */
  marketplace: boolean;
};

export function buildNavSections({
  accountType,
  isProfessional,
  isRoleKnown,
  dashboardPath,
  isSuperuser,
  marketplace,
}: NavInput): NavSection[] {
  // Oversight only. An administrator moderates the marketplace, reads the
  // system log and works the application queue; they do not brief advocates,
  // hold reviews or keep a dashboard of their own matters.
  if (isSuperuser) {
    return [
      {
        label: 'Admin',
        items: [
          {
            to: href('/admin/dashboard'),
            label: 'Overview',
            icon: LayoutDashboard,
          },
          {
            to: href('/admin/logs'),
            label: 'System logs',
            icon: ScrollText,
          },
          {
            to: href('/admin/chat-logs'),
            label: 'Chat logs',
            icon: MessageSquareText,
            prefix: true,
          },
          {
            to: href('/admin/applications'),
            label: 'Applications',
            icon: ClipboardCheck,
          },
          {
            to: href('/admin/marketplace'),
            label: 'Moderation',
            icon: ShieldCheck,
          },
          {
            to: href('/admin/reviews'),
            label: 'Reported reviews',
            icon: Flag,
          },
        ],
      },
    ];
  }

  // The research tools are the platform's own, and belong to every signed-in
  // account that is not an administrator.
  const researchSection: NavSection = {
    label: 'Research',
    items: [
      { to: href('/'), label: 'Home', icon: Home },
      { to: href('/chatbot'), label: 'Ask Sheria Lab', icon: MessageCircle },
      { to: href('/search'), label: 'Legal research', icon: BookOpen },
      { to: href('/constitution'), label: 'Constitution', icon: Landmark },
    ],
  };

  if (!marketplace) return [researchSection];

  // Withheld until the role is known: a default is not an answer, and offering
  // an advocate the chance to "join as an advocate" is how the old menu read to
  // people who had already been approved.
  if (!isRoleKnown) return [researchSection];

  if (isProfessional) {
    const isFirm = accountType === 'firm_admin';

    return [
      researchSection,
      {
        label: isFirm ? 'Firm' : 'Practice',
        items: [
          { to: dashboardPath, label: 'Dashboard', icon: LayoutDashboard },
          // Requests received, and only those. A professional account has no
          // outgoing requests to list, so there is no "My requests" here to
          // confuse with this one.
          {
            to: href('/marketplace/inbox'),
            label: 'Requests',
            icon: Inbox,
          },
          {
            to: href('/marketplace/conversations'),
            label: 'Messages',
            icon: MessagesSquare,
            prefix: true,
          },
          // No reviews entry: a professional cannot write one — a review is a
          // client's account of being represented — and the ones written about
          // them live on their dashboard, beside the rating they affect.
        ],
      },
    ];
  }

  return [
    researchSection,
    {
      label: 'Marketplace',
      items: [
        { to: href('/find-legal-help'), label: 'Find a lawyer', icon: Scale },
        {
          to: href('/marketplace/requests'),
          label: 'My requests',
          icon: Send,
          prefix: true,
        },
        {
          to: href('/marketplace/conversations'),
          label: 'Messages',
          icon: MessagesSquare,
          prefix: true,
        },
        { to: href('/marketplace/reviews'), label: 'My reviews', icon: Star },
        { to: dashboardPath, label: 'Dashboard', icon: LayoutDashboard },
        {
          to: href('/join-marketplace'),
          label: 'Join as an advocate',
          icon: Scale,
        },
      ],
    },
  ];
}
