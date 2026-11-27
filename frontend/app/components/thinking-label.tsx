/**
 * ThinkingLabel — narrated research indicator for the chatbot.
 *
 * Research wording appears ONLY when the backend streams a real `tool`
 * frame for a search/lookup it is actually performing (surfaced via
 * chat-slice's `thinkingActivity`). Between real signals we show neutral
 * waiting phrases that claim nothing — never "consulting the
 * Constitution" while the bot is merely classifying a greeting. (The old
 * fake research cycle sent us debugging a backend problem that didn't
 * exist.) Gold pulse, brand voice — used by every chat surface.
 */

import { useEffect, useState } from 'react';
import { useThinkingActivity } from '~/store/chat-store';

// Neutral by design: these describe waiting, not work we may not be doing.
const THINKING_PHRASES = ['Reading your question…', 'Thinking…'];

export function ThinkingLabel() {
  const activity = useThinkingActivity();
  const [phraseIndex, setPhraseIndex] = useState(0);

  useEffect(() => {
    if (activity) return; // a real tool signal is showing — don't cycle over it
    const interval = setInterval(
      // Advance and hold on the last phrase — cycling back to "Reading your
      // question…" mid-wait would read as the bot starting over.
      () => setPhraseIndex((i) => Math.min(i + 1, THINKING_PHRASES.length - 1)),
      2400
    );
    return () => clearInterval(interval);
  }, [activity]);

  const label = activity ?? THINKING_PHRASES[phraseIndex];

  return (
    <div className="flex items-center gap-3">
      <div className="relative flex h-2.5 w-2.5 flex-shrink-0">
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-gold-400/60" />
        <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-gold-500" />
      </div>
      <p
        key={label}
        className="animate-in fade-in slide-in-from-bottom-1 text-sm font-medium text-brand-900/65 duration-300"
      >
        {label}
      </p>
    </div>
  );
}
