/**
 * A short notice pointing at the control that caused it — "Sign in to rate
 * responses" above the thumbs, "Each attachment must be 5 MB or smaller" above
 * the paperclip. A line of small text elsewhere on the page was easy to miss.
 *
 * Controlled by `message`: a string opens it, null closes it. It closes itself
 * after `durationMs`, on its X, or on a click elsewhere.
 */

import { useEffect, useRef, type ReactNode } from 'react';
import { Info, X } from 'lucide-react';
import { Popover as PopoverPrimitive } from 'radix-ui';

import { Popover, PopoverAnchor } from '~/components/ui/popover';

const DEFAULT_DURATION_MS = 5000;

export function NoticePopover({
  message,
  onDismiss,
  children,
  side = 'top',
  durationMs = DEFAULT_DURATION_MS,
}: Readonly<{
  message: string | null | undefined;
  onDismiss: () => void;
  children: ReactNode;
  side?: 'top' | 'bottom' | 'left' | 'right';
  durationMs?: number;
}>) {
  // Callers pass inline arrows; a ref keeps the timer from restarting on
  // every parent render.
  const dismissRef = useRef(onDismiss);
  dismissRef.current = onDismiss;

  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(() => dismissRef.current(), durationMs);
    return () => window.clearTimeout(timer);
  }, [message, durationMs]);

  return (
    <Popover
      open={!!message}
      onOpenChange={(open) => {
        if (!open) onDismiss();
      }}
    >
      <PopoverAnchor asChild>
        <div className="inline-flex gap-1">{children}</div>
      </PopoverAnchor>
      <PopoverPrimitive.Portal>
        <PopoverPrimitive.Content
          side={side}
          align="center"
          sideOffset={8}
          collisionPadding={16}
          // A notice must not pull focus out of the composer mid-typing.
          onOpenAutoFocus={(e) => e.preventDefault()}
          role="status"
          aria-live="polite"
          className="z-50 flex max-w-[min(20rem,calc(100vw-2rem))] items-start gap-2.5 rounded-xl bg-brand-950 py-2.5 pl-3 pr-2 text-sm text-white shadow-lg data-[state=open]:animate-in data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95 data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=closed]:zoom-out-95"
        >
          <Info
            className="mt-0.5 h-4 w-4 shrink-0 text-brand-300"
            aria-hidden
          />
          <span className="leading-snug">{message}</span>
          <button
            type="button"
            onClick={onDismiss}
            className="-my-0.5 shrink-0 rounded-md p-1 text-white/70 transition-colors hover:bg-white/10 hover:text-white"
            aria-label="Dismiss"
          >
            <X className="h-3.5 w-3.5" />
          </button>
          <PopoverPrimitive.Arrow
            className="fill-brand-950"
            width={12}
            height={6}
          />
        </PopoverPrimitive.Content>
      </PopoverPrimitive.Portal>
    </Popover>
  );
}
