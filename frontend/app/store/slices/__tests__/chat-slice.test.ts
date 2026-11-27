import { describe, expect, it } from 'vitest';
import chatReducer, {
  finishStreamingTurn,
  settleStreamingTurn,
  type ChatSession,
} from '../chat-slice';

/**
 * Regression cover for the "Still writing…" hang: a streaming bubble that
 * outlived its request because the only two paths that cleared the flag both
 * required the stream to end a particular way.
 */

function stateWithStreamingTurn() {
  const session: ChatSession = {
    id: 'session-1',
    title: 'Eviction notice',
    messages: [
      {
        id: 'local-user-1',
        role: 'user',
        content: 'Can my landlord evict me without notice?',
        timestamp: '2026-09-08T10:00:00.000Z',
      },
      {
        id: 'local-assistant-1',
        role: 'assistant',
        content: '',
        timestamp: '2026-09-08T10:00:00.000Z',
        streaming: true,
      },
    ],
    createdAt: '2026-09-08T10:00:00.000Z',
    updatedAt: '2026-09-08T10:00:00.000Z',
  };

  return {
    ...chatReducer(undefined, { type: '@@INIT' }),
    sessions: [session],
    currentSessionId: 'session-1',
  };
}

const assistantOf = (state: ReturnType<typeof chatReducer>) =>
  state.sessions[0].messages[1];

describe('settleStreamingTurn', () => {
  it('clears a bubble left streaming when the stream ended with no final frame', () => {
    const next = chatReducer(
      stateWithStreamingTurn(),
      settleStreamingTurn({
        sessionId: 'session-1',
        messageId: 'local-assistant-1',
      })
    );

    expect(assistantOf(next).streaming).toBe(false);
    expect(assistantOf(next).content).toMatch(/something went wrong/i);
  });

  it('leaves an already-finished turn untouched', () => {
    const finished = chatReducer(
      stateWithStreamingTurn(),
      finishStreamingTurn({
        sessionId: 'session-1',
        messageId: 'local-assistant-1',
        response: 'A landlord must issue notice.',
        sources: [],
      })
    );

    const next = chatReducer(
      finished,
      settleStreamingTurn({
        sessionId: 'session-1',
        messageId: 'local-assistant-1',
      })
    );

    expect(assistantOf(next).streaming).toBe(false);
    expect(assistantOf(next).content).toBe('A landlord must issue notice.');
  });

  it('is a no-op when the turn was dropped and the message is gone', () => {
    const state = stateWithStreamingTurn();
    expect(() =>
      chatReducer(
        state,
        settleStreamingTurn({ sessionId: 'session-1', messageId: 'missing' })
      )
    ).not.toThrow();
  });
});
