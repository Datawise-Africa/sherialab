import type { ChangeEvent, FormEvent, KeyboardEvent } from 'react';
import { useEffect, useRef } from 'react';
import { Send, Paperclip, X } from 'lucide-react';
import { NoticePopover } from '~/components/notice-popover';
import { Button } from '~/components/ui/button';
import { Textarea } from '~/components/ui/textarea';

// Application-level input cap, kept in lockstep with the backend's
// `SHERIA_MAX_USER_INPUT_CHARS`. The backend hard-caps at 4000 chars
// as a defensive wall; the UI caps at 2000 as the comfort limit. The
// gap is intentional — the UI guides users toward focused questions
// without ever risking a 413 from the backend.
const MAX_INPUT_CHARS = 2000;
// Show the live counter once the user is within this many chars of
// the cap. Below the threshold the counter is hidden to keep the
// composer visually quiet.
const COUNTER_WARNING_AT = MAX_INPUT_CHARS - 200;

interface ChatInputProps {
  inputValue: string;
  isLoading: boolean;
  attachments: File[];
  attachmentError?: string | null;
  onDismissAttachmentError: () => void;
  /** Uploads are stored with the conversation, so they need an account. */
  canAttach: boolean;
  onAttachBlocked: () => void;
  onInputChange: (value: string) => void;
  onSubmit: (e: FormEvent) => void;
  onFileSelect: (e: ChangeEvent<HTMLInputElement>) => void;
  onRemoveAttachment: (index: number) => void;
}

export function ChatInput({
  inputValue,
  isLoading,
  attachments,
  attachmentError,
  onDismissAttachmentError,
  canAttach,
  onAttachBlocked,
  onInputChange,
  onSubmit,
  onFileSelect,
  onRemoveAttachment,
}: Readonly<ChatInputProps>) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Auto-grow the textarea to fit content (up to ~6 lines), then
  // scroll inside. Resetting to "auto" first lets the height shrink
  // back down when the user deletes content.
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [inputValue]);

  const handleKeyPress = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    // Enter submits, Shift+Enter inserts a newline. Now that the
    // composer is a real <textarea>, the hint in the footer is no
    // longer a lie.
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      onSubmit(e as unknown as FormEvent);
    }
  };

  const handleChange = (e: ChangeEvent<HTMLTextAreaElement>) => {
    // Defence in depth — `maxLength` on the element blocks typing
    // past the cap, but a paste event in some browsers can still
    // deliver an oversized string; slice here to be sure.
    const next = e.target.value.slice(0, MAX_INPUT_CHARS);
    onInputChange(next);
  };

  const charCount = inputValue.length;
  const showCounter = charCount >= COUNTER_WARNING_AT;
  const atLimit = charCount >= MAX_INPUT_CHARS;

  return (
    <div className="border-t border-brand-900/10 bg-white/95 px-4 py-4 backdrop-blur-sm sm:px-6">
      <div className="mx-auto w-full max-w-4xl">
        {attachments.length > 0 && (
          <ul className="mb-3 space-y-2">
            {attachments.map((file, index) => (
              <li
                key={file.name}
                className="flex items-center justify-between rounded-lg border border-brand-900/10 bg-brand-50/60 px-3 py-2"
              >
                <span className="flex min-w-0 flex-1 items-center gap-2">
                  <Paperclip
                    className="h-3.5 w-3.5 shrink-0 text-brand-900/65"
                    aria-hidden
                  />
                  <span className="truncate text-xs text-brand-900">
                    {file.name}
                  </span>
                  <span className="shrink-0 text-xs text-brand-900/65">
                    {(file.size / 1024).toFixed(1)} KB
                  </span>
                </span>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => onRemoveAttachment(index)}
                  className="h-6 w-6 shrink-0 p-0 text-brand-900/65 hover:bg-brand-500/10 hover:text-brand-900"
                  aria-label={`Remove ${file.name}`}
                >
                  <X className="h-3 w-3" />
                </Button>
              </li>
            ))}
          </ul>
        )}

        {/* One container with the controls inside it. Three boxes in a row —
            textarea, paperclip, send — is what made the composer read as
            unfinished next to the products this is measured against. */}
        <form onSubmit={onSubmit}>
          <div className="rounded-2xl border border-brand-900/15 bg-white transition-colors focus-within:border-brand-500/40 focus-within:ring-1 focus-within:ring-brand-500/15">
            <Textarea
              ref={textareaRef}
              value={inputValue}
              onChange={handleChange}
              onKeyDown={handleKeyPress}
              placeholder="Ask about Kenyan law, court cases, or legal procedures…"
              disabled={isLoading}
              rows={1}
              maxLength={MAX_INPUT_CHARS}
              aria-label="Legal question"
              className="max-h-[200px] min-h-[52px] w-full resize-none border-0 bg-transparent px-4 py-3.5 text-brand-950 shadow-none placeholder:text-brand-900/65 focus-visible:ring-0 focus-visible:ring-offset-0"
            />

            <div className="flex items-center gap-2 px-2 pb-2">
              <input
                ref={fileInputRef}
                type="file"
                multiple
                onChange={onFileSelect}
                className="hidden"
                accept=".pdf,.docx,.txt"
              />
              {/* Kept visible when signed out so the feature is discoverable;
                  the click explains why it needs an account instead. */}
              <NoticePopover
                message={attachmentError}
                onDismiss={onDismissAttachmentError}
              >
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() =>
                    canAttach
                      ? fileInputRef.current?.click()
                      : onAttachBlocked()
                  }
                  disabled={isLoading}
                  className="h-9 w-9 rounded-lg p-0 text-brand-900/70 hover:bg-brand-500/10 hover:text-brand-900"
                  aria-label="Attach a file"
                  title="Attach a file"
                >
                  <Paperclip className="h-4 w-4" />
                </Button>
              </NoticePopover>

              <div className="ml-auto flex items-center gap-2">
                {showCounter && (
                  <span
                    className={
                      atLimit
                        ? 'text-xs tabular-nums text-rose-600'
                        : 'text-xs tabular-nums text-brand-900/70'
                    }
                    aria-live="polite"
                  >
                    {charCount}/{MAX_INPUT_CHARS}
                  </span>
                )}
                <Button
                  type="submit"
                  disabled={isLoading || !inputValue.trim()}
                  className="h-9 rounded-lg bg-brand-600 px-4 text-white hover:bg-brand-500 disabled:opacity-40"
                >
                  <Send className="h-4 w-4" />
                  <span className="ml-1.5 hidden sm:inline">Send</span>
                </Button>
              </div>
            </div>
          </div>
        </form>

        <p className="mt-2 text-center text-xs leading-relaxed text-brand-900/70">
          Sheria Lab provides legal information, not legal advice · Enter to
          send · Shift + Enter for a new line
        </p>
      </div>
    </div>
  );
}
