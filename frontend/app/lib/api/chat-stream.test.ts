import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { buildChatRequestBody, streamChatMessage } from './chat-stream';

describe('buildChatRequestBody', () => {
  it('sends query, preferences, and every document as multipart data', () => {
    const first = new File(['claim'], 'claim.txt', { type: 'text/plain' });
    const second = new File(['reply'], 'reply.txt', { type: 'text/plain' });

    const body = buildChatRequestBody('Compare these submissions', {
      attachments: [first, second],
      preferences: {
        audience: 'legal_professional',
        responseStyle: 'formal',
        detailLevel: 'comprehensive',
        includeExamples: true,
        includeCaseLaw: true,
        includeProcedures: true,
        language: 'english',
        focusArea: 'civil',
        responseLength: 'long',
      },
    });

    expect(body.get('query')).toBe('Compare these submissions');
    expect(JSON.parse(String(body.get('preferences'))).audience).toBe(
      'legal_professional'
    );
    expect(body.getAll('attachments')).toEqual([first, second]);
  });
});

describe('streamChatMessage idle timeout', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  /** A body whose reader never yields, and only settles when aborted. */
  function silentStreamFetch() {
    let signal: AbortSignal | undefined;
    const fetchMock = vi.fn(async (_url: string, init: RequestInit) => {
      signal = init.signal ?? undefined;
      return {
        ok: true,
        status: 200,
        body: {
          getReader: () => ({
            read: () =>
              new Promise((_resolve, reject) => {
                signal?.addEventListener(
                  'abort',
                  () =>
                    reject(
                      new DOMException(
                        'The operation was aborted.',
                        'AbortError'
                      )
                    ),
                  { once: true }
                );
              }),
          }),
        },
      };
    });
    vi.stubGlobal('fetch', fetchMock);
    return fetchMock;
  }

  it('gives up on a stream that goes silent instead of hanging forever', async () => {
    silentStreamFetch();

    const pending = streamChatMessage('conversation-1', 'Is this lawful?', {});
    const assertion = expect(pending).rejects.toThrow(/stopped responding/i);

    await vi.advanceTimersByTimeAsync(60_000);
    await assertion;
  });

  it('stays open while the stream is merely slow', async () => {
    silentStreamFetch();

    const pending = streamChatMessage('conversation-1', 'Is this lawful?', {});
    const settled = vi.fn();
    pending.then(settled, settled);

    // Under the idle ceiling: a long research phase must not be cut off.
    await vi.advanceTimersByTimeAsync(45_000);
    expect(settled).not.toHaveBeenCalled();

    await vi.advanceTimersByTimeAsync(20_000);
    await pending.catch(() => {});
  });
});
