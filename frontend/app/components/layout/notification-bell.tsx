/**
 * The notification bell (spec §52).
 *
 * Until this existed, every state change in the marketplace was silent: a
 * client learned their request was accepted by going and looking, and an
 * advocate learned their profile was rejected the same way — moderation notes
 * included. This is where those arrive.
 *
 * Only rendered for signed-in users; the query is disabled otherwise, so an
 * anonymous visitor never polls an endpoint that would 401.
 */

import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router';
import {
  Bell,
  BadgeCheck,
  CheckCheck,
  Inbox,
  MessageSquare,
  ShieldAlert,
  Star,
  ThumbsUp,
  XCircle,
  type LucideIcon,
} from 'lucide-react';
import { Button } from '~/components/ui/button';
import {
  useMarkNotificationReadMutation,
  useNotificationsQuery,
} from '~/features/marketplace';
import { useAuthStore } from '~/features/auth';
import type {
  AppNotification,
  NotificationKind,
} from '~/lib/types/marketplace';
import { cn } from '~/lib/utils';

/** One icon per kind, so the feed is scannable without reading every title. */
const KIND_ICONS: Record<NotificationKind, LucideIcon> = {
  request_received: Inbox,
  request_accepted: ThumbsUp,
  request_declined: XCircle,
  message_received: MessageSquare,
  review_received: Star,
  profile_approved: BadgeCheck,
  profile_rejected: XCircle,
  profile_info_requested: ShieldAlert,
  profile_suspended: ShieldAlert,
  badge_activated: BadgeCheck,
};

const formatWhen = (value: string) => {
  const diffMinutes = Math.round(
    (Date.now() - new Date(value).getTime()) / 60000
  );
  if (diffMinutes < 1) return 'just now';
  if (diffMinutes < 60) return `${diffMinutes}m ago`;
  if (diffMinutes < 60 * 24) return `${Math.round(diffMinutes / 60)}h ago`;
  return `${Math.round(diffMinutes / (60 * 24))}d ago`;
};

function NotificationRow({
  notification,
  onNavigate,
}: Readonly<{ notification: AppNotification; onNavigate: () => void }>) {
  const markRead = useMarkNotificationReadMutation();
  const Icon = KIND_ICONS[notification.kind] ?? Bell;

  const handleClick = () => {
    if (!notification.is_read) markRead.mutate(notification.id);
    onNavigate();
  };

  const body = (
    <div className="flex gap-3">
      <Icon
        className={cn(
          'mt-0.5 h-4 w-4 shrink-0',
          notification.is_read ? 'text-brand-900/30' : 'text-brand-800'
        )}
        aria-hidden
      />
      <div className="min-w-0 flex-1">
        <p
          className={cn(
            'text-sm',
            notification.is_read
              ? 'text-brand-900/70'
              : 'font-medium text-brand-950'
          )}
        >
          {notification.title}
        </p>
        {notification.body && (
          <p className="mt-0.5 line-clamp-2 text-xs text-brand-900/65">
            {notification.body}
          </p>
        )}
        <p className="mt-1 text-[11px] text-brand-900/65">
          {formatWhen(notification.created_at)}
        </p>
      </div>
      {!notification.is_read && (
        <span
          className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-brand-800"
          aria-label="Unread"
        />
      )}
    </div>
  );

  const className = cn(
    'block w-full px-4 py-3 text-left transition-colors duration-150 hover:bg-brand-900/5',
    !notification.is_read && 'bg-brand-500/5'
  );

  // A notification without a destination is still worth marking read.
  if (!notification.link) {
    return (
      <button type="button" onClick={handleClick} className={className}>
        {body}
      </button>
    );
  }

  return (
    <Link to={notification.link} onClick={handleClick} className={className}>
      {body}
    </Link>
  );
}

/**
 * `tone` exists because the bell now sits on two different surfaces: the dark
 * marketing header and the light in-app top bar. Default stays dark so the
 * public header is untouched.
 */
export function NotificationBell({
  tone = 'dark',
}: Readonly<{ tone?: 'dark' | 'light' }> = {}) {
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const notifications = useNotificationsQuery(false, isAuthenticated);
  const markAllRead = useMarkNotificationReadMutation();

  // Close on an outside click. Registered only while open so the app is not
  // listening to every document click for a panel nobody opened.
  useEffect(() => {
    if (!isOpen) return;

    const handle = (event: MouseEvent) => {
      if (!containerRef.current?.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    globalThis.document?.addEventListener('mousedown', handle);
    return () => globalThis.document?.removeEventListener('mousedown', handle);
  }, [isOpen]);

  if (!isAuthenticated) return null;

  const items = notifications.data?.results ?? [];
  const unread = notifications.data?.unread_count ?? 0;

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setIsOpen((open) => !open)}
        aria-label={
          unread > 0 ? `Notifications, ${unread} unread` : 'Notifications'
        }
        aria-expanded={isOpen}
        className={cn(
          'relative flex h-9 w-9 items-center justify-center rounded-lg transition-colors duration-200',
          tone === 'light'
            ? 'text-brand-900/70 hover:bg-brand-900/5 hover:text-brand-950'
            : 'text-brand-100/80 hover:bg-brand-50/10 hover:text-brand-50'
        )}
      >
        <Bell className="h-4.5 w-4.5" />
        {unread > 0 && (
          <span className="absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-gold-400 px-1 text-[10px] font-medium text-brand-950">
            {unread > 9 ? '9+' : unread}
          </span>
        )}
      </button>

      {isOpen && (
        <div className="absolute right-0 z-50 mt-2 w-80 overflow-hidden rounded-xl border border-brand-800/10 bg-white shadow-xl sm:w-96">
          <div className="flex items-center justify-between border-b border-brand-800/10 px-4 py-3">
            <p className="text-sm font-medium text-brand-950">Notifications</p>
            {unread > 0 && (
              <Button
                variant="ghost"
                size="sm"
                className="h-auto px-2 py-1 text-xs"
                disabled={markAllRead.isPending}
                onClick={() => markAllRead.mutate(undefined)}
              >
                <CheckCheck className="mr-1 h-3 w-3" />
                Mark all read
              </Button>
            )}
          </div>

          <div className="max-h-96 overflow-y-auto">
            {notifications.isLoading ? (
              <p className="px-4 py-8 text-center text-sm text-brand-900/65">
                Loading…
              </p>
            ) : items.length === 0 ? (
              <div className="px-4 py-10 text-center">
                <Bell
                  className="mx-auto h-6 w-6 text-brand-900/20"
                  aria-hidden
                />
                <p className="mt-2 text-sm text-brand-900/65">Nothing yet</p>
                <p className="mt-1 text-xs text-brand-900/65">
                  We&apos;ll tell you when a request, message or decision
                  arrives.
                </p>
              </div>
            ) : (
              <ul className="divide-y divide-brand-800/8">
                {items.map((notification) => (
                  <li key={notification.id}>
                    <NotificationRow
                      notification={notification}
                      onNavigate={() => setIsOpen(false)}
                    />
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
