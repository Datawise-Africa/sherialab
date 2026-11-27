/**
 * `/marketplace/conversations` — every thread, both sides (spec §48).
 *
 * One list component serves clients and professionals alike: `participant` is
 * always the *other* party, so a user who is a client in one thread and an
 * advocate in another sees a single coherent list.
 */

import { useState } from 'react';
import { Link } from 'react-router';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Card, CardContent } from '~/components/ui/card';
import { useConversationsQuery } from '~/features/marketplace';
import { formatDateTime, formatRelative } from '~/lib/utils/date';
import { generateSEOTags } from '~/lib/utils/seo';
import { cn } from '~/lib/utils';

import {
  RequestListSkeleton,
  RequestsEmpty,
  RequireAuth,
} from './_components/request-shell';
import { requireSession } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'My Conversations',
    description:
      'Private conversations with the advocates and law firms you are working with.',
    url: '/marketplace/conversations',
  });
}

function ConversationList() {
  const [unreadOnly, setUnreadOnly] = useState(false);
  const conversations = useConversationsQuery(undefined, unreadOnly);

  const threads = conversations.data?.results ?? [];
  const totalUnread = conversations.data?.total_unread ?? 0;

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="pb-6">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-light tracking-tight text-brand-950">
            Conversations
          </h1>
          {totalUnread > 0 && (
            <Badge className="bg-brand-800 text-brand-50">
              {totalUnread} unread
            </Badge>
          )}
        </div>
        <p className="mt-1 text-sm text-brand-900/65">
          Private threads. A conversation opens when a request is accepted.
        </p>
      </header>

      <div className="flex flex-wrap gap-2 pb-6">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setUnreadOnly(false)}
          className={cn(
            'border border-brand-800/10 text-brand-900/70',
            !unreadOnly && 'bg-brand-800 text-brand-50'
          )}
        >
          All
        </Button>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setUnreadOnly(true)}
          className={cn(
            'border border-brand-800/10 text-brand-900/70',
            unreadOnly && 'bg-brand-800 text-brand-50'
          )}
        >
          Unread
        </Button>
      </div>

      {conversations.isLoading ? (
        <RequestListSkeleton />
      ) : threads.length === 0 ? (
        <RequestsEmpty
          title={unreadOnly ? 'Nothing unread' : 'No conversations yet'}
          description={
            unreadOnly
              ? 'You are up to date on every thread.'
              : 'When a professional accepts your request — or you accept one — the conversation opens here.'
          }
        />
      ) : (
        <div className="space-y-3">
          {threads.map((thread) => (
            <Link
              key={thread.id}
              to={`/marketplace/conversations/${thread.id}`}
              className="block"
            >
              <Card
                className={cn(
                  'border-brand-800/10 transition-shadow duration-200 hover:shadow-md',
                  thread.unread_count > 0 && 'border-brand-500/30 bg-white'
                )}
              >
                <CardContent className="p-5">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="truncate text-base font-medium text-brand-950">
                          {thread.participant.name}
                        </h2>
                        {thread.unread_count > 0 && (
                          <Badge className="bg-brand-800 text-brand-50">
                            {thread.unread_count}
                          </Badge>
                        )}
                      </div>
                      <p className="mt-0.5 truncate text-sm text-brand-900/65">
                        {thread.subject} · {thread.practice_area}
                      </p>
                    </div>
                    <span
                      className="shrink-0 text-xs text-brand-900/65"
                      // "5m ago" is the right unit in a list read by recency,
                      // but it hides the actual time the thread then shows on
                      // its own clock (PS14).
                      title={formatDateTime(thread.last_message_at)}
                    >
                      {formatRelative(thread.last_message_at)}
                    </span>
                  </div>

                  {thread.last_message && (
                    <p
                      className={cn(
                        'mt-3 line-clamp-1 text-sm',
                        thread.unread_count > 0
                          ? 'font-medium text-brand-950'
                          : 'text-brand-900/65'
                      )}
                    >
                      {thread.last_message.is_mine && (
                        <span className="text-brand-900/65">You: </span>
                      )}
                      {thread.last_message.preview}
                    </p>
                  )}
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export default function ConversationsPage() {
  return (
    <div className="min-h-screen bg-brand-50/40">
      <RequireAuth
        title="Sign in to see your conversations"
        description="Conversations are private to you and the professional you are working with."
      >
        <ConversationList />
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
export const middleware = [requireSession];
