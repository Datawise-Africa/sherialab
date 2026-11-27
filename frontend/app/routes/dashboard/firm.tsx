/**
 * `/dashboard/firm` — the firm administrator's home (spec §82).
 *
 * Scoped by membership, not by account: a user may administer several firms, so
 * this picks one and offers a switcher. An ordinary firm member sees the
 * "register a firm" prompt rather than a permission error, which is what the
 * backend does too — it returns an empty inbox rather than a 403.
 */

import { useState } from 'react';
import { Link } from 'react-router';
import {
  Inbox,
  MapPin,
  MessageSquare,
  Star,
  UserPlus,
  Users,
} from 'lucide-react';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import {
  useConversationsQuery,
  useFirmManageQuery,
  useInboxQuery,
  useMyFirmsQuery,
  useProfileReviewsQuery,
} from '~/features/marketplace';
import { generateSEOTags } from '~/lib/utils/seo';

import { RequireAuth } from '~/routes/marketplace/_components/request-shell';

import { FirmProfileForm } from './_components/firm-profile-form';
import {
  FIRM_TABS,
  PracticeTabs,
  TabPlaceholder,
  usePracticeTab,
} from './_components/practice-tabs';
import { SubmissionChecklist } from '~/routes/marketplace/_components/onboarding-shell';
import {
  DashboardHeader,
  EmptyLine,
  LoadFailed,
  NoProfilePrompt,
  PanelCard,
  ProfileStatusChip,
  StatCard,
} from './_components/dashboard-cards';
import { requireProfessional } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'Firm Dashboard',
    description:
      'Manage your law firm profile, offices, team and client requests on Sheria Lab.',
    url: '/dashboard/firm',
  });
}

function FirmPanel({ firmId }: Readonly<{ firmId: string }>) {
  const tab = usePracticeTab();
  const firmQuery = useFirmManageQuery(firmId);
  const inbox = useInboxQuery();
  const conversations = useConversationsQuery();
  // Only a live profile has public reviews to count.
  const reviews = useProfileReviewsQuery(
    'firm',
    firmQuery.data?.is_public ? firmQuery.data.id : undefined
  );

  if (firmQuery.isLoading) return <EmptyLine>Loading…</EmptyLine>;
  if (firmQuery.isError || !firmQuery.data) {
    return <EmptyLine>That firm could not be loaded.</EmptyLine>;
  }

  const firm = firmQuery.data;
  // The shared inbox covers both hats; these are the firm-side rows.
  const firmRequests = (inbox.data?.results ?? []).filter(
    (request) => request.target_type === 'firm'
  );
  const pending = firmRequests.filter((request) => request.can_respond).length;
  const activeMembers = firm.members.filter((member) => member.is_active);

  if (tab === 'profile') {
    return (
      <>
        <PracticeTabs active={tab} tabs={FIRM_TABS} />
        <FirmProfileForm firm={firm} />
      </>
    );
  }

  if (tab !== 'overview') {
    return (
      <>
        <PracticeTabs active={tab} tabs={FIRM_TABS} />
        <TabPlaceholder tab={tab} tabs={FIRM_TABS} />
      </>
    );
  }

  return (
    <div className="space-y-6">
      <PracticeTabs active={tab} tabs={FIRM_TABS} />
      <Card className="border-brand-800/10">
        <CardContent className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-medium text-brand-950">
                  {firm.public_name}
                </h2>
                <ProfileStatusChip status={firm.status} />
              </div>
              <p className="mt-1 text-sm text-brand-900/65">
                {firm.status === 'approved' &&
                  'Your firm is live on the marketplace.'}
                {firm.status === 'draft' &&
                  'Your firm is a draft and is not visible to clients yet.'}
                {(firm.status === 'submitted' ||
                  firm.status === 'under_review') &&
                  "Our team is reviewing the firm. We'll be in touch once it's done."}
                {firm.status === 'rejected' &&
                  'The firm was not approved. You can edit it and resubmit.'}
                {firm.status === 'suspended' &&
                  'The firm is suspended and not visible. Please contact support.'}
              </p>
            </div>

            <div className="flex flex-wrap gap-2">
              {firm.is_public && (
                <Button asChild variant="outline" size="sm">
                  <Link to={`/firms/${firm.id}`}>View public profile</Link>
                </Button>
              )}
              {firm.is_editable && (
                <Button asChild size="sm">
                  <Link to="/dashboard/firm?tab=profile">Manage firm</Link>
                </Button>
              )}
            </div>
          </div>

          {firm.is_editable && firm.submission_errors.length > 0 && (
            <div className="mt-4">
              <SubmissionChecklist profile={firm} />
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard
          label="Requests awaiting you"
          value={pending}
          to="/marketplace/inbox"
          icon={Inbox}
          highlight
          isLoading={inbox.isLoading}
        />
        <StatCard
          label="Unread messages"
          value={conversations.data?.total_unread ?? 0}
          to="/marketplace/conversations"
          icon={MessageSquare}
          highlight
          isLoading={conversations.isLoading}
        />
        <StatCard
          label="Team members"
          value={activeMembers.length}
          to="/dashboard/firm?tab=profile"
          icon={Users}
        />
        <StatCard
          label="Offices"
          value={firm.offices.length}
          to="/dashboard/firm?tab=profile"
          icon={MapPin}
        />
        {/* Reviews are written about a firm, never by one, so this is where a
            firm meets them — beside the rating they move, on the dashboard
            that is theirs. */}
        <StatCard
          label="Reviews"
          value={reviews.data?.count ?? 0}
          to={firm.is_public ? `/firms/${firm.id}` : '/dashboard/firm'}
          icon={Star}
          isLoading={reviews.isLoading}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <PanelCard
          title="Firm requests"
          action={
            <Button asChild variant="ghost" size="sm">
              <Link to="/marketplace/inbox">Open inbox</Link>
            </Button>
          }
        >
          {inbox.isLoading ? (
            <EmptyLine>Loading…</EmptyLine>
          ) : firmRequests.length === 0 ? (
            <EmptyLine>
              No client requests to the firm yet. Only firm administrators see
              these.
            </EmptyLine>
          ) : (
            <ul className="space-y-2">
              {firmRequests.slice(0, 4).map((request) => (
                <li
                  key={request.id}
                  className="rounded-lg border border-brand-800/10 p-3"
                >
                  <p className="truncate text-sm font-medium text-brand-950">
                    {request.title}
                  </p>
                  <p className="mt-0.5 text-xs text-brand-900/65">
                    {request.client_name} · {request.status_display}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </PanelCard>

        <PanelCard
          title="Team"
          action={
            <Button asChild variant="ghost" size="sm">
              <Link to="/dashboard/firm?tab=profile">Manage</Link>
            </Button>
          }
        >
          {activeMembers.length === 0 ? (
            <EmptyLine>No team members yet.</EmptyLine>
          ) : (
            <ul className="space-y-2">
              {activeMembers.slice(0, 5).map((member) => (
                <li
                  key={member.id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-brand-800/10 p-3"
                >
                  <span className="min-w-0 truncate text-sm text-brand-950">
                    {member.name}
                  </span>
                  <span className="shrink-0 text-xs text-brand-900/65">
                    {member.title || member.role.replace(/_/g, ' ')}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </PanelCard>
      </div>
    </div>
  );
}

function FirmDashboard() {
  const myFirms = useMyFirmsQuery();
  const [selectedId, setSelectedId] = useState<string | null>(null);

  if (myFirms.isLoading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-16 text-center sm:px-6">
        <p className="text-sm text-brand-900/65">Loading…</p>
      </div>
    );
  }

  // Same reasoning as the advocate dashboard: `?? []` on a failed request
  // would read as "you administer no firms", which is a claim we cannot make
  // when we never got an answer.
  if (myFirms.isError) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
        <DashboardHeader
          title="Firm dashboard"
          subtitle="We could not load your firms just now."
        />
        <LoadFailed
          title="Your firms could not be loaded"
          body="This is a problem reaching the server, not a problem with your firm. Nothing has been lost — try again in a moment."
          onRetry={() => void myFirms.refetch()}
          isRetrying={myFirms.isFetching}
        />
      </div>
    );
  }

  const administered = (myFirms.data ?? []).filter(
    (entry) => entry.is_firm_admin
  );
  const activeId = selectedId ?? administered[0]?.firm.id ?? null;

  if (!activeId) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
        <DashboardHeader
          title="Firm dashboard"
          subtitle="You don't administer a firm on this account yet."
        />
        <NoProfilePrompt
          title="Register a law firm"
          body="Add your offices, your team and your documents, then start receiving client requests. Only firm administrators can manage a firm."
          cta="Register a law firm"
          to="/dashboard/firm?tab=profile"
        />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
      <DashboardHeader
        title="Firm dashboard"
        subtitle="Your firm profile, team and client requests."
        action={
          // "Manage firm" lives on the profile card below, where it is gated on
          // `is_editable` and sits beside the status it depends on. Two of them
          // on one screen, one of which worked on a locked firm, was Y6.
          <div className="flex flex-wrap gap-2">
            <Button asChild variant="outline">
              <Link to="/marketplace/invitations">
                <UserPlus className="mr-1.5 h-3.5 w-3.5" />
                Invite past clients
              </Link>
            </Button>
          </div>
        }
      />

      {administered.length > 1 && (
        <div className="flex flex-wrap gap-2 pb-5">
          {administered.map((entry) => (
            <Button
              key={entry.firm.id}
              size="sm"
              variant={entry.firm.id === activeId ? 'default' : 'ghost'}
              className="border border-brand-800/10"
              onClick={() => setSelectedId(entry.firm.id)}
            >
              {entry.firm.name}
            </Button>
          ))}
        </div>
      )}

      <FirmPanel firmId={activeId} />
    </div>
  );
}

export default function FirmDashboardPage() {
  return (
    <div className="min-h-screen bg-brand-50/40">
      <RequireAuth
        title="Sign in to see your firm dashboard"
        description="Firm management is limited to firm administrators."
      >
        <FirmDashboard />
      </RequireAuth>
    </div>
  );
}

/**
 * Refused on the server, before this route renders a byte.
 *
 * `.server` so it never reaches the browser bundle. The in-page guard stays as
 * the answer for a client-side navigation; this is what stops a typed URL from
 * rendering the surface at all, rather than showing it and bouncing.
 */
export const middleware = [requireProfessional];
