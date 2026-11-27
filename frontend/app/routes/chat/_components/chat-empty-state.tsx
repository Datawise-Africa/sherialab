/**
 * The blank chat.
 *
 * Four suggested questions that actually start a conversation, instead of the
 * previous badge-plus-two-buttons-plus-four-inert-pills. "Case Law / Statutes
 * / Procedures / Rights" looked like filters and did nothing when clicked;
 * "Start New Chat" started a chat you were already in.
 */

import { ChevronRight, Zap } from 'lucide-react';

const suggestions = [
  'What are the requirements for filing a case in Kenya?',
  'Explain the constitutional right to fair administrative action',
  'How does the bail system work in Kenya?',
  'What is the process for land dispute resolution?',
];

export function ChatEmptyState({
  onAsk,
}: Readonly<{ onAsk: (question: string) => void }>) {
  return (
    <div className="flex flex-col items-center justify-center py-10 text-center">
      <span className="mb-5 flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-600">
        <Zap className="h-6 w-6 text-white" aria-hidden />
      </span>

      <h2 className="text-2xl font-semibold tracking-tight text-brand-950">
        What would you like to know?
      </h2>
      <p className="mt-2 max-w-md text-sm text-brand-900/70">
        Ask about Kenyan case law or the Constitution. Answers cite what they
        are based on.
      </p>

      <div className="mt-8 grid w-full max-w-2xl grid-cols-1 gap-2 sm:grid-cols-2">
        {suggestions.map((question) => (
          <button
            key={question}
            type="button"
            onClick={() => onAsk(question)}
            className="group rounded-xl border border-brand-900/10 bg-white p-4 text-left transition-colors hover:border-brand-500/30 hover:bg-brand-50/60"
          >
            <span className="flex items-start gap-2.5">
              <ChevronRight
                className="mt-0.5 h-4 w-4 shrink-0 text-brand-700/60 transition-transform group-hover:translate-x-0.5"
                aria-hidden
              />
              <span className="text-sm text-brand-900 group-hover:text-brand-950">
                {question}
              </span>
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
