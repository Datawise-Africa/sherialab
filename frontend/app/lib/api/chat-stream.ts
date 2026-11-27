/**
 * Streaming chat client.
 *
 * The chat message endpoint returns Server-Sent Events (text/event-stream), so
 * we use `fetch` + a ReadableStream reader rather than axios — axios buffers
 * the whole response body before resolving, which defeats streaming.
 *
 * Because this bypasses the axios interceptors, it replicates the pieces that
 * matter for this endpoint: the Bearer token, the anonymous-id header, and the
 * two guarded responses (403 free-limit → auth-wall modal, 401 → clear auth).
 * It does NOT do the silent token-refresh-and-retry the axios client does; a
 * 401 mid-session simply surfaces as an error (acceptable for a chat send).
 */

import { getAnonId } from '~/lib/api/anon-id';
import { store } from '~/store';
import { clearAuth } from '~/store/slices/auth-slice';
import { openModal } from '~/store/slices/modal-slice';
import type { ChatConfig } from '~/store/slices/chat-slice';

export interface StreamSource {
  case: string;
  url?: string;
  source?: string;
}

export interface StreamFinal {
  response: string;
  sources: StreamSource[];
  intent?: string;
  query_type?: string;
  interaction_id?: string | null;
  user_message_id?: string;
  assistant_message_id?: string;
}

export interface StreamCallbacks {
  onSources?: (sources: StreamSource[]) => void;
  onToken?: (text: string) => void;
  onFinal?: (data: StreamFinal) => void;
  /** Live research activity: the backend emits one frame per tool call the
   *  model makes (searching case law, reading a specific case…). Purely
   *  informational — used to narrate the wait, never required. */
  onTool?: (name: string, args: Record<string, unknown>) => void;
}

export interface StreamRequestOptions {
  attachments?: File[];
  preferences?: ChatConfig;
}

/** Raised when the anonymous free-usage limit is hit — the auth-wall modal is
 *  already opened, so callers should swallow this rather than show an error. */
export class FreeLimitReachedError extends Error {
  constructor() {
    super('free_limit_reached');
    this.name = 'FreeLimitReachedError';
  }
}

/** Translate the two guarded HTTP statuses (403 free-limit, 401 expired) into
 *  their side effects, and throw on any non-streamable response. */
async function assertStreamable(response: Response): Promise<void> {
  if (response.status === 403) {
    const data = (await response.json().catch(() => null)) as {
      reason?: string;
      feature?: string;
      limit?: number;
    } | null;
    if (data?.reason === 'free_limit_reached') {
      store.dispatch(
        openModal({
          key: 'authWall',
          data: { feature: data.feature, limit: data.limit },
        })
      );
      throw new FreeLimitReachedError();
    }
    throw new Error('You do not have permission to send this message.');
  }
  if (response.status === 401) {
    store.dispatch(clearAuth());
    throw new Error('Your session has expired. Please sign in again.');
  }
  if (!response.ok) {
    const data = (await response.json().catch(() => null)) as {
      error?: string;
      detail?: string;
    } | null;
    throw new Error(
      data?.error || data?.detail || `Request failed (${response.status}).`
    );
  }
}

export function buildChatRequestBody(
  query: string,
  options: StreamRequestOptions = {}
): FormData {
  const body = new FormData();
  body.append('query', query);
  if (options.preferences) {
    body.append('preferences', JSON.stringify(options.preferences));
  }
  for (const file of options.attachments ?? []) {
    body.append('attachments', file, file.name);
  }
  return body;
}

/** Parse and dispatch one SSE `data:` frame. Throws on an `error` event. */
function dispatchFrame(frame: string, callbacks: StreamCallbacks): void {
  const line = frame.trim();
  if (!line.startsWith('data:')) return;
  const payload = line.slice(5).trim();
  if (!payload) return;

  let event: {
    type: string;
    text?: string;
    sources?: StreamSource[];
    name?: string;
    args?: Record<string, unknown>;
    error?: string;
  } & Partial<StreamFinal>;
  try {
    event = JSON.parse(payload);
  } catch {
    return; // ignore a malformed frame rather than kill the stream
  }

  switch (event.type) {
    case 'token':
      if (event.text) callbacks.onToken?.(event.text);
      break;
    case 'sources':
      callbacks.onSources?.(event.sources ?? []);
      break;
    case 'tool':
      if (event.name) callbacks.onTool?.(event.name, event.args ?? {});
      break;
    case 'final':
      callbacks.onFinal?.(event as StreamFinal);
      break;
    case 'error':
      throw new Error(event.error || 'The assistant failed to respond.');
  }
}

/** Give up if the connection goes completely silent for this long.
 *
 * The server emits a `: keepalive` comment every 15s through the long quiet
 * stretch of triage + research, and those bytes reset this timer — so silence
 * for a full minute means the connection is dead, not that the answer is slow.
 *
 * Without this there was no timeout anywhere in the chain. A stalled stream
 * left `reader.read()` pending forever: the promise never settled, so the
 * thunk never resolved or rejected and the bubble sat on "Still writing…" for
 * hours. The keepalives that keep nginx from dropping a healthy turn are
 * exactly what stops it dropping a wedged one, so the client has to be the
 * thing that gives up.
 */
const STREAM_IDLE_TIMEOUT_MS = 60_000;

export async function streamChatMessage(
  conversationId: string,
  query: string,
  callbacks: StreamCallbacks,
  signal?: AbortSignal,
  options: StreamRequestOptions = {}
): Promise<void> {
  // NB: deliberately no `Accept: text/event-stream`. The endpoint is a DRF
  // APIView, which runs content negotiation before our handler — an Accept it
  // has no renderer for would 406 before streaming starts. The default `*/*`
  // matches DRF's JSON renderer (which we then bypass by returning a raw
  // StreamingHttpResponse).
  const headers: Record<string, string> = {};
  // No Authorization header: this goes through `/bff`, which reads the session
  // cookie and attaches the token server-side like every other call.
  const anonId = getAnonId();
  if (anonId) headers['X-Anon-Id'] = anonId;

  // Own the abort internally so the idle timer can tear the connection down,
  // while still honouring a caller-supplied signal.
  const controller = new AbortController();
  if (signal) {
    if (signal.aborted) controller.abort();
    else
      signal.addEventListener('abort', () => controller.abort(), {
        once: true,
      });
  }

  let idleTimer: ReturnType<typeof setTimeout> | undefined;
  let timedOut = false;
  const resetIdleTimer = () => {
    if (idleTimer) clearTimeout(idleTimer);
    idleTimer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, STREAM_IDLE_TIMEOUT_MS);
  };

  try {
    resetIdleTimer();

    const base = '/bff/api';
    const response = await fetch(
      `${base}/chatbot/conversations/${conversationId}/messages/`,
      {
        method: 'POST',
        headers,
        body: buildChatRequestBody(query, options),
        signal: controller.signal,
      }
    );

    await assertStreamable(response);

    const body = response.body;
    if (!body) throw new Error('This response is not streamable.');

    const reader = body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      resetIdleTimer();

      buffer += decoder.decode(value, { stream: true });

      // SSE frames are separated by a blank line. Keep the trailing partial
      // frame in the buffer until its terminator arrives.
      const frames = buffer.split('\n\n');
      buffer = frames.pop() ?? '';

      for (const frame of frames) dispatchFrame(frame, callbacks);
    }
  } catch (error) {
    // An abort we raised ourselves surfaces as a generic AbortError, which
    // would read to the user as "something went wrong" with no clue why.
    if (timedOut) {
      throw new Error(
        'The assistant stopped responding. Please try asking again.'
      );
    }
    throw error;
  } finally {
    if (idleTimer) clearTimeout(idleTimer);
  }
}
