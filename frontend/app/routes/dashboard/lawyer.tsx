/**
 * `/dashboard/lawyer` — the advocate's home (spec §82).
 *
 * The status banner earns its place at the top. Nothing notifies an advocate
 * when their profile is approved, rejected or suspended — there is no
 * notification infrastructure in the repo — so signing in and seeing this is
 * currently the *only* way they find out. The rejection notes are surfaced here
 * for the same reason.
 */

import { Link } from 'react-router';
import { Inbox, MessageSquare, Star, UserCog, UserPlus } from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import {
  useConversationsQuery,
  useInboxQuery,
  useMyLawyerOnboardingQuery,
  useProfileReviewsQuery,
} from '~/features/marketplace';
import type { MyLawyerProfile } from '~/lib/types/marketplace';
import { generateSEOTags } from '~/lib/utils/seo';

import { RequireAuth } from '~/routes/marketplace/_components/request-shell';

import { AdvocateProfileForm } from './_components/advocate-profile-form';
import {
  PracticeTabs,
  TabPlaceholder,
  usePracticeTab,
} from './_components/practice-tabs';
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
    title: 'Advocate Dashboard',
    description:
      'Manage your advocate profile, client requests and conversations on Sheria Lab.',
    url: '/dashboard/lawyer',
  });
}

/**
 * What the advocate most needs to know, in the words the status actually
 * means. `rejected` and `suspended` carry an action; `approved` does not.
 */
function StatusPanel({ profile }: Readonly<{ profile: MyLawyerProfile }>) {
  const { status } = profile;

  return (
    <Card className="border-brand-800/10">
      <CardContent className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-medium text-brand-950">
                {profile.public_name}
              </h2>
              <ProfileStatusChip status={status} />
            </div>
            <p className="mt-1 text-sm text-brand-900/65">
              {status === 'approved' &&
                'Your profile is live. Clients can find and contact you.'}
              {status === 'draft' &&
                'Your profile is a draft. It is not visible to clients yet.'}
              {(status === 'submitted' || status === 'under_review') &&
                "Our team is reviewing your profile. We'll be in touch once it's done."}
              {status === 'rejected' &&
                'Your profile was not approved. You can edit it and resubmit.'}
              {status === 'suspended' &&
                'Your profile is suspended and not visible. Please contact support.'}
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            {profile.is_public && (
              <Button asChild variant="outline" size="sm">
                <Link to={`/lawyers/${profile.id}`}>View public profile</Link>
              </Button>
            )}
            {profile.is_editable && (
              <Button asChild size="sm">
                <Link to="/dashboard/lawyer?tab=profile">Edit profile</Link>
              </Button>
            )}
          </div>
        </div>

        {/*
          The old `submission_errors` checklist is gone with the wizard: a
          profile now exists only because an administrator approved an
          application, so there is nothing left for the advocate to submit.
        */}
      </CardContent>
    </Card>
  );
}

function LawyerDashboard() {
  const tab = usePracticeTab();
  const profileQuery = useMyLawyerOnboardingQuery();
  const inbox = useInboxQuery();
  const conversations = useConversationsQuery();

  const profile = profileQuery.data;
  // Only an approved profile has public reviews worth showing.
  const reviews = useProfileReviewsQuery(
    'lawyer',
    profile?.is_public ? profile.id : undefined
  );

  if (profileQuery.isLoading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-16 text-center sm:px-6">
        <p className="text-sm text-brand-900/65">Loading…</p>
      </div>
    );
  }

  /*
    An error is not an answer. `useMyLawyerOnboardingQuery` maps a real 404 to
    `null` and rethrows everything else, so `undefined` here means the request
    failed — a stale token, a dropped connection, a 500. Falling through to the
    prompt below would tell an approved advocate they have no profile.
  */
  if (profileQuery.isError) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
        <DashboardHeader
          title="Advocate dashboard"
          subtitle="We could not load your profile just now."
        />
        <LoadFailed
          title="Your profile could not be loaded"
          body="This is a problem reaching the server, not a problem with your profile. Nothing has been lost — try again in a moment."
          onRetry={() => void profileQuery.refetch()}
          isRetrying={profileQuery.isFetching}
        />
      </div>
    );
  }

  if (!profile) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
        <DashboardHeader
          title="Advocate dashboard"
          subtitle="You don't have an advocate profile on this account yet."
        />
        <NoProfilePrompt
          title="Join as an advocate"
          body="Create your profile, add your credentials, and start receiving client requests. It is free to join and free to be listed."
          cta="Create an advocate profile"
          to="/dashboard/lawyer?tab=profile"
        />
      </div>
    );
  }

  const pending = inbox.data?.pending_count ?? 0;
  const unread = conversations.data?.total_unread ?? 0;
  const reviewCount = reviews.data?.count ?? profile.review_count;

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
      <DashboardHeader
        title="Advocate dashboard"
        subtitle="Your profile, client requests and conversations."
        action={
          // Only worth offering once the profile is live — an invited review
          // has nowhere to appear until then.
          profile.is_public ? (
            <Button asChild variant="outline">
              <Link to="/marketplace/invitations">
                <UserPlus className="mr-1.5 h-3.5 w-3.5" />
                Invite past clients
              </Link>
            </Button>
          ) : undefined
        }
      />

      <PracticeTabs active={tab} />

      {tab === 'profile' ? (
        <AdvocateProfileForm profile={profile} />
      ) : tab !== 'overview' ? (
        <TabPlaceholder tab={tab} />
      ) : (
        <div className="space-y-6">
          <StatusPanel profile={profile} />

          {profile.status === 'rejected' && (
            <Alert variant="destructive">
              <AlertDescription>
                Our team has been in touch with the reason. Update your profile
                and submit it again — nothing is lost.
              </AlertDescription>
            </Alert>
          )}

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
              value={unread}
              to="/marketplace/conversations"
              icon={MessageSquare}
              highlight
              isLoading={conversations.isLoading}
            />
            <StatCard
              label="Reviews"
              value={reviewCount}
              to={
                profile.is_public
                  ? `/lawyers/${profile.id}`
                  : '/dashboard/lawyer'
              }
              icon={Star}
              isLoading={reviews.isLoading}
            />
            <StatCard
              label="Profile"
              value={profile.practice_areas.length}
              to="/dashboard/lawyer?tab=profile"
              icon={UserCog}
            />
          </div>

          <PanelCard
            title="Requests awaiting a response"
            action={
              <Button asChild variant="ghost" size="sm">
                <Link to="/marketplace/inbox">Open inbox</Link>
              </Button>
            }
          >
            {inbox.isLoading ? (
              <EmptyLine>Loading…</EmptyLine>
            ) : (inbox.data?.results ?? []).filter((r) => r.can_respond)
                .length === 0 ? (
              <EmptyLine>
                Nothing waiting on you. New client requests appear here.
              </EmptyLine>
            ) : (
              <ul className="space-y-2">
                {(inbox.data?.results ?? [])
                  .filter((request) => request.can_respond)
                  .slice(0, 4)
                  .map((request) => (
                    <li
                      key={request.id}
                      className="rounded-lg border border-brand-800/10 p-3"
                    >
                      <p className="truncate text-sm font-medium text-brand-950">
                        {request.title}
                      </p>
                      <p className="mt-0.5 text-xs text-brand-900/65">
                        {request.client_name} · {request.practice_area}
                      </p>
                    </li>
                  ))}
              </ul>
            )}
          </PanelCard>
        </div>
      )}
    </div>
  );
}

export default function LawyerDashboardPage() {
  return (
    <div className="min-h-screen bg-brand-50/40">
      <RequireAuth
        title="Sign in to see your advocate dashboard"
        description="Your profile and client requests are private to your account."
      >
        <LawyerDashboard />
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
