/**
 * `/marketplace/conversations/:id` — one thread (spec §49–§51).
 *
 * Oldest-first, because it is a transcript rather than a feed. The first
 * message is the client's original request description, seeded when the
 * conversation opened, so the thread carries its own context and there is no
 * need to re-render the request above it.
 *
 * Delivery is polled, not pushed — see `useConversationThread`. That has one
 * visible consequence worth designing around: a message can take up to the
 * poll interval to appear for the other side, so a sent message is appended
 * locally the moment the POST returns rather than waiting for the next tick.
 */

import { useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router';
import {
  ArrowLeft,
  FileImage,
  FileText,
  Loader2,
  Paperclip,
  Send,
  X,
} from 'lucide-react';
import { Alert, AlertDescription } from '~/components/ui/alert';
import { Badge } from '~/components/ui/badge';
import { Button } from '~/components/ui/button';
import { Textarea } from '~/components/ui/textarea';
import {
  ATTACHMENT_ACCEPT,
  ATTACHMENT_MAX_BYTES,
  conversationService,
  useConversationQuery,
  useConversationThread,
  useMarkConversationReadMutation,
  useSendMessageMutation,
} from '~/features/marketplace';
import type { Message } from '~/lib/types/marketplace';
import { formatDateTime, formatTime } from '~/lib/utils/date';
import { useAuthStore } from '~/features/auth';
import { generateSEOTags } from '~/lib/utils/seo';
import { cn } from '~/lib/utils';

import { ProfileNotFound, ProfileSkeleton } from './_components/profile-shell';
import { RequireAuth } from './_components/request-shell';
import { requireSession } from '~/lib/auth/middleware.server';

export function meta() {
  return generateSEOTags({
    title: 'Conversation',
    description: 'A private conversation with a legal professional.',
  });
}

const IMAGE_EXTENSIONS = ['.png', '.jpg', '.jpeg', '.webp', '.gif'];

const isImageName = (name: string) =>
  IMAGE_EXTENSIONS.some((ext) => name.toLowerCase().endsWith(ext));

/** `1.4 MB`, or nothing at all when the server could not measure the file. */
const formatBytes = (bytes: number | null) => {
  if (!bytes || bytes < 0) return '';
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.round(kb)} KB`;
  return `${(kb / 1024).toFixed(1)} MB`;
};

const formatDay = (value: string) =>
  new Date(value).toLocaleDateString('en-KE', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  });

/** Attachment downloads need the auth header, so a plain href will not do. */
function AttachmentLink({ message }: Readonly<{ message: Message }>) {
  const [isDownloading, setIsDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const download = async () => {
    if (!message.attachment_url) return;
    setIsDownloading(true);
    setError(null);
    try {
      const blob = await conversationService.downloadAttachment(
        message.attachment_url
      );
      const objectUrl = URL.createObjectURL(blob);
      const anchor = globalThis.document.createElement('a');
      anchor.href = objectUrl;
      anchor.download = message.attachment_filename || 'attachment';
      anchor.click();
      URL.revokeObjectURL(objectUrl);
    } catch {
      setError('That file could not be downloaded.');
    } finally {
      setIsDownloading(false);
    }
  };

  const name = message.attachment_filename || 'Attachment';
  const Icon = isImageName(name) ? FileImage : FileText;

  return (
    <div className="mt-2">
      {/* The chip used to be a filename and a paperclip: no size, no file kind,
          and nothing saying that clicking it downloads rather than opens
          (X14). The composer states the rule; the sent file now states what it
          actually is. */}
      <button
        type="button"
        onClick={download}
        disabled={isDownloading}
        className="inline-flex max-w-full items-center gap-2 rounded-lg border border-current/20 px-2.5 py-1.5 text-left text-xs underline-offset-2 hover:underline"
      >
        {isDownloading ? (
          <Loader2 className="h-4 w-4 shrink-0 animate-spin" aria-hidden />
        ) : (
          <Icon className="h-4 w-4 shrink-0" aria-hidden />
        )}
        <span className="min-w-0">
          <span className="block truncate font-medium">{name}</span>
          <span className="block opacity-70">
            {[formatBytes(message.attachment_size), 'downloads']
              .filter(Boolean)
              .join(' · ')}
          </span>
        </span>
      </button>
      {error && <p className="mt-1 text-xs text-rose-600">{error}</p>}
    </div>
  );
}

function MessageBubble({ message }: Readonly<{ message: Message }>) {
  return (
    <div
      className={cn('flex', message.is_mine ? 'justify-end' : 'justify-start')}
    >
      <div
        className={cn(
          'max-w-[85%] rounded-2xl px-4 py-2.5 sm:max-w-[70%]',
          message.is_mine
            ? 'bg-brand-800 text-brand-50'
            : 'border border-brand-800/10 bg-white text-brand-950'
        )}
      >
        {!message.is_mine && (
          <p className="mb-1 text-xs font-medium text-brand-900/65">
            {message.sender_name}
          </p>
        )}

        {message.content && (
          <p className="text-sm leading-relaxed whitespace-pre-wrap">
            {message.content}
          </p>
        )}

        {message.attachment_url && <AttachmentLink message={message} />}

        <p
          className={cn(
            'mt-1 text-right text-[11px]',
            message.is_mine ? 'text-brand-100/70' : 'text-brand-900/65'
          )}
          title={formatDateTime(message.created_at)}
        >
          {formatTime(message.created_at)}
          {/* Read state is "seen by the other side" — one flag, not a receipt. */}
          {message.is_mine && message.is_read && ' · Read'}
        </p>
      </div>
    </div>
  );
}

function Thread({ id }: Readonly<{ id: string }>) {
  const conversation = useConversationQuery(id);
  const { messages, isLoading, error, appendMessage } =
    useConversationThread(id);
  const sendMessage = useSendMessageMutation(id);
  const markRead = useMarkConversationReadMutation();

  const [draft, setDraft] = useState('');
  const [attachment, setAttachment] = useState<File | null>(null);
  const [attachmentError, setAttachmentError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  // Marking read is idempotent, so firing once per thread open is enough.
  useEffect(() => {
    if (!id) return;
    markRead.mutate(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length]);

  const isClosed = conversation.data?.status === 'closed';
  // A client reads the matter on its own page; a professional's copy of it
  // lives in the inbox list, which has no per-request route.
  const isClient = useAuthStore(
    (state) => (state.user?.account_type ?? 'client') === 'client'
  );

  const pickAttachment = (file: File | null) => {
    setAttachmentError(null);
    if (!file) {
      setAttachment(null);
      return;
    }
    if (file.size > ATTACHMENT_MAX_BYTES) {
      setAttachmentError('Files must be 10 MB or smaller.');
      return;
    }
    setAttachment(file);
  };

  const submit = () => {
    const content = draft.trim();
    if (!content && !attachment) return;

    sendMessage.mutate(
      { content, attachment },
      {
        onSuccess: (message) => {
          // Append immediately — the next poll is up to 5s away.
          appendMessage(message);
          setDraft('');
          setAttachment(null);
          if (fileInputRef.current) fileInputRef.current.value = '';
        },
      }
    );
  };

  if (conversation.isLoading || isLoading) return <ProfileSkeleton />;

  if (conversation.isError || !conversation.data) {
    return (
      <ProfileNotFound
        title="Conversation not found"
        description="This conversation is not available. It may belong to someone else, or the link may be out of date."
      />
    );
  }

  const thread = conversation.data;

  // Day separators: a transcript spanning weeks is unreadable without them.
  let lastDay = '';

  return (
    <div className="mx-auto flex min-h-screen max-w-3xl flex-col px-4 sm:px-6 lg:px-8">
      <header className="border-b border-brand-800/10 py-5">
        <Link
          to="/marketplace/conversations"
          className="inline-flex items-center gap-1.5 text-sm text-brand-900/65 transition-colors duration-200 hover:text-brand-950"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          All conversations
        </Link>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <h1 className="text-xl font-medium text-brand-950">
            {thread.participant.name}
          </h1>
          {isClosed && <Badge variant="outline">Closed</Badge>}
        </div>
        <p className="mt-0.5 text-sm text-brand-900/65">
          {/* The matter is the reason this thread exists, and its description,
              county and contact details were two navigations away (PS15). The
              client's own request has a page; the professional's copy lives in
              the inbox list, so each side links where it can actually read
              it. */}
          <Link
            to={
              isClient
                ? `/marketplace/requests/${thread.legal_request_id}`
                : '/marketplace/inbox'
            }
            className="font-medium text-brand-900 underline-offset-4 hover:text-brand-700 hover:underline"
          >
            {thread.subject}
          </Link>{' '}
          · {thread.practice_area}
        </p>
      </header>

      <div className="flex-1 space-y-3 py-6">
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {messages.map((message) => {
          const day = formatDay(message.created_at);
          const showDay = day !== lastDay;
          lastDay = day;

          return (
            <div key={message.id} className="space-y-3">
              {showDay && (
                <div className="flex justify-center">
                  <span className="rounded-full bg-brand-900/5 px-3 py-0.5 text-[11px] text-brand-900/65">
                    {day}
                  </span>
                </div>
              )}
              <MessageBubble message={message} />
            </div>
          );
        })}

        <div ref={bottomRef} />
      </div>

      <div className="sticky bottom-0 border-t border-brand-800/10 bg-brand-50/95 py-4 backdrop-blur">
        {isClosed ? (
          <p className="py-2 text-center text-sm text-brand-900/65">
            This conversation is closed.
          </p>
        ) : (
          <>
            {sendMessage.isError && (
              <Alert variant="destructive" className="mb-3">
                <AlertDescription>{sendMessage.error.message}</AlertDescription>
              </Alert>
            )}
            {attachmentError && (
              <Alert variant="destructive" className="mb-3">
                <AlertDescription>{attachmentError}</AlertDescription>
              </Alert>
            )}

            {attachment && (
              <div className="mb-2 flex items-center gap-2 rounded-lg border border-brand-800/10 bg-white px-3 py-2 text-sm">
                <Paperclip
                  className="h-3.5 w-3.5 text-brand-900/65"
                  aria-hidden
                />
                <span className="min-w-0 flex-1 truncate text-brand-950">
                  {attachment.name}
                </span>
                <button
                  type="button"
                  onClick={() => pickAttachment(null)}
                  aria-label="Remove attachment"
                  className="text-brand-900/65 hover:text-brand-950"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            )}

            <div className="flex items-end gap-2">
              <input
                ref={fileInputRef}
                type="file"
                accept={ATTACHMENT_ACCEPT}
                className="hidden"
                onChange={(event) =>
                  pickAttachment(event.target.files?.[0] ?? null)
                }
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="Attach a file"
                onClick={() => fileInputRef.current?.click()}
                className="border border-brand-800/10"
              >
                <Paperclip className="h-4 w-4" />
              </Button>

              <Textarea
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={(event) => {
                  // Enter sends; Shift+Enter is a newline.
                  if (event.key === 'Enter' && !event.shiftKey) {
                    event.preventDefault();
                    submit();
                  }
                }}
                rows={1}
                placeholder="Write a message…"
                className="max-h-40 min-h-[42px] flex-1 resize-none bg-white"
              />

              <Button
                type="button"
                onClick={submit}
                disabled={
                  sendMessage.isPending || (!draft.trim() && !attachment)
                }
                aria-label="Send message"
              >
                {sendMessage.isPending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Send className="h-4 w-4" />
                )}
              </Button>
            </div>
            <p className="mt-2 text-[11px] text-brand-900/65">
              PDF, PNG, JPG or WEBP · up to 10 MB
            </p>
          </>
        )}
      </div>
    </div>
  );
}

export default function ConversationDetailPage() {
  const { id } = useParams();

  return (
    <div className="min-h-screen bg-brand-50/40">
      <RequireAuth
        title="Sign in to open this conversation"
        description="Conversations are private to you and the professional you are working with."
      >
        {id ? <Thread id={id} /> : null}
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
