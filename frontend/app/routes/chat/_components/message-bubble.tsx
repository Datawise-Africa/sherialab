/**
 * One message.
 *
 * Ported from the monolith rather than rewritten: the split version rendered
 * `message.content` as plain text, so every answer arrived as a wall with its
 * markdown syntax showing, and there was no way to rate, copy or hear one.
 *
 * The bubble owns its own actions instead of taking eight callbacks from the
 * page — feedback is the only one that needs the page's mutation, and it comes
 * in as a single handler.
 */

import { useState } from 'react';
import {
  Check,
  Copy,
  FileText,
  Loader2,
  ThumbsDown,
  ThumbsUp,
  Volume2,
  VolumeX,
} from 'lucide-react';

import MarkdownRenderer from '~/components/markdown-renderer';
import { NoticePopover } from '~/components/notice-popover';
import { ThinkingLabel } from '~/components/thinking-label';
import { Button } from '~/components/ui/button';
import type { Message } from '~/store/chat-store';
import type { MessageSource } from '~/store/slices/chat-slice';
import { cn } from '~/lib/utils';

export type FeedbackHandler = (
  interactionId: string,
  liked: boolean
) => void | Promise<void>;

export function MessageBubble({
  message,
  index,
  onFeedback,
  pendingFeedbackId,
  feedbackNotice,
  onDismissFeedbackNotice,
}: Readonly<{
  message: Message;
  index: number;
  onFeedback: FeedbackHandler;
  pendingFeedbackId: string | null;
  /** Shown above this answer's thumbs, e.g. "Sign in to rate responses." */
  feedbackNotice: string | null;
  onDismissFeedbackNotice: () => void;
}>) {
  const [copied, setCopied] = useState(false);
  const [speaking, setSpeaking] = useState(false);

  const isUser = message.role === 'user';
  // "Waiting" is a bubble that exists but has nothing in it yet. It gets the
  // thinking narration and none of the actions — there is nothing to copy,
  // read aloud or rate.
  const isWaiting = !isUser && message.streaming && !message.content;

  const copy = () => {
    navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const speak = () => {
    const synth = globalThis.window?.speechSynthesis;
    if (!synth) return;

    if (speaking) {
      synth.cancel();
      setSpeaking(false);
      return;
    }

    synth.cancel();
    const utterance = new SpeechSynthesisUtterance(message.content);
    utterance.rate = 0.9;
    utterance.onstart = () => setSpeaking(true);
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    synth.speak(utterance);
  };

  // Older sessions were stored before `sources` existed on the message; fall
  // back to the case names so history still shows what it can.
  const sources: MessageSource[] = message.sources?.length
    ? message.sources
    : (message.caseReferences ?? []).map((name) => ({ case: name }));

  const rated = message.feedbackSubmitted;
  const ratingPending =
    !!message.interactionId && pendingFeedbackId === message.interactionId;

  return (
    <div
      className={cn(
        'flex animate-in fade-in slide-in-from-bottom-2 duration-300',
        isUser ? 'justify-end' : 'justify-start'
      )}
      style={{ animationDelay: `${index * 40}ms` }}
    >
      <div
        className={cn(
          'relative min-w-0 rounded-2xl px-5 py-4',
          // An answer can carry a table or a long citation; a question is a
          // sentence. Sizing them the same is what squeezed the tables.
          isUser
            ? 'max-w-2xl rounded-br-none bg-brand-600 text-white'
            : 'max-w-3xl rounded-bl-none border border-brand-900/10 bg-white text-brand-950'
        )}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap text-sm leading-relaxed sm:text-base">
            {message.content}
          </p>
        ) : isWaiting ? (
          <ThinkingLabel />
        ) : (
          <MarkdownRenderer
            content={message.content}
            className="prose prose-sm max-w-none text-sm prose-headings:text-brand-950 prose-p:text-brand-950/85 sm:text-base"
          />
        )}

        {/* What the answer was based on.
            The API has been sending these all along — the stream's `sources`
            event, and the final payload — and the client stored them. Nothing
            rendered them, so the product's central claim ("with the citations
            to prove it") was invisible on the one screen that makes it. */}
        {!isUser && !message.streaming && sources.length > 0 && (
          <div className="mt-4 border-t border-brand-900/10 pt-3">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-brand-900/70">
              Based on
            </p>
            <ul className="mt-2 space-y-1.5">
              {sources.map((source) => (
                <li key={`${source.case}-${source.url ?? ''}`}>
                  {source.url ? (
                    <a
                      href={source.url}
                      target="_blank"
                      rel="noreferrer"
                      className="group flex items-start gap-1.5 text-sm text-brand-700 hover:text-brand-800"
                    >
                      <FileText
                        className="mt-0.5 h-3.5 w-3.5 shrink-0"
                        aria-hidden
                      />
                      <span className="underline decoration-brand-600/30 underline-offset-2 group-hover:decoration-brand-600/60">
                        {source.case}
                      </span>
                    </a>
                  ) : (
                    <span className="flex items-start gap-1.5 text-sm text-brand-900/80">
                      <FileText
                        className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand-900/65"
                        aria-hidden
                      />
                      {source.case}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Answers stream in whole reviewed parts with pauses between them, so
            a partial answer must never look finished. */}
        {!isUser && message.streaming && message.content && (
          <span className="mt-3 flex items-center gap-2 text-xs text-brand-900/70">
            <Loader2 className="h-3 w-3 animate-spin" aria-hidden />
            Still writing…
          </span>
        )}

        {!isWaiting && (
          <div
            className={cn(
              'mt-4 flex items-center justify-between border-t pt-3',
              isUser ? 'border-white/15' : 'border-brand-900/10'
            )}
          >
            <span
              className={cn(
                'text-xs',
                isUser ? 'text-white/70' : 'text-brand-900/70'
              )}
            >
              {new Date(message.timestamp).toLocaleTimeString([], {
                hour: '2-digit',
                minute: '2-digit',
              })}
            </span>

            <div className="flex gap-1">
              {!isUser && message.interactionId && (
                <NoticePopover
                  message={feedbackNotice}
                  onDismiss={onDismissFeedbackNotice}
                >
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={rated || ratingPending}
                    onClick={() => onFeedback(message.interactionId!, true)}
                    className={cn(
                      'h-8 w-8 p-0',
                      rated && message.feedbackLiked === true
                        ? 'text-brand-700'
                        : 'text-brand-900/70 hover:bg-brand-500/10 hover:text-brand-800'
                    )}
                    aria-label="Like response"
                    title={rated ? 'Already rated' : 'Like this response'}
                  >
                    <ThumbsUp className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={rated || ratingPending}
                    onClick={() => onFeedback(message.interactionId!, false)}
                    className={cn(
                      'h-8 w-8 p-0',
                      rated && message.feedbackLiked === false
                        ? 'text-rose-600'
                        : 'text-brand-900/70 hover:bg-rose-500/10 hover:text-rose-600'
                    )}
                    aria-label="Dislike response"
                    title={rated ? 'Already rated' : 'Dislike this response'}
                  >
                    <ThumbsDown className="h-4 w-4" />
                  </Button>
                </NoticePopover>
              )}

              {!isUser && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={speak}
                  className="h-8 w-8 p-0 text-brand-900/70 hover:bg-brand-500/10 hover:text-brand-800"
                  aria-label={speaking ? 'Stop reading' : 'Read aloud'}
                  title={speaking ? 'Stop reading' : 'Read aloud'}
                >
                  {speaking ? (
                    <VolumeX className="h-4 w-4" />
                  ) : (
                    <Volume2 className="h-4 w-4" />
                  )}
                </Button>
              )}

              <Button
                variant="ghost"
                size="sm"
                onClick={copy}
                className={cn(
                  'h-8 w-8 p-0',
                  isUser
                    ? 'text-white/70 hover:bg-white/10 hover:text-white'
                    : 'text-brand-900/70 hover:bg-brand-500/10 hover:text-brand-800'
                )}
                aria-label="Copy message"
                title="Copy message"
              >
                {copied ? (
                  <Check className="h-4 w-4" />
                ) : (
                  <Copy className="h-4 w-4" />
                )}
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function TypingIndicator() {
  return (
    <div className="flex justify-start">
      <div className="rounded-2xl rounded-bl-none border border-brand-900/10 bg-white px-5 py-4">
        <ThinkingLabel />
      </div>
    </div>
  );
}
