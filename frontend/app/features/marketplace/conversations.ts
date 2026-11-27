/**
 * Conversations and messaging (spec §48–§51).
 *
 * A conversation is created by *acceptance*, never by a client action — there
 * is no "start a conversation" endpoint. So nothing here creates one; the
 * thread simply exists once a request is accepted.
 *
 * There is no realtime layer. The repo has no broker, and the chatbot's SSE
 * streams one user their own AI response — it cannot fan out to a second
 * participant. The thread is therefore polled with a `?since=` cursor, which
 * is what `useConversationThread` below manages.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import {
  useMutation,
  useQuery,
  useQueryClient,
  type UseQueryOptions,
} from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';
import { getApiErrorMessage } from '~/lib/api/errors';
import type {
  ConversationListResponse,
  ConversationStatus,
  ConversationSummary,
  Message,
  MessageThreadResponse,
} from '~/lib/types/marketplace';

import { marketplaceKeys } from './query-keys';

/** How often an open thread asks for new messages. */
export const THREAD_POLL_INTERVAL = 5000;

/** Matches the backend allowlist for message attachments. */
export const ATTACHMENT_ACCEPT = '.pdf,.png,.jpg,.jpeg,.webp';
export const ATTACHMENT_MAX_BYTES = 10 * 1024 * 1024;

export const conversationService = {
  list: async (status?: ConversationStatus, unreadOnly = false) => {
    const params = new URLSearchParams();
    if (status) params.set('status', status);
    if (unreadOnly) params.set('unread', 'true');
    const { data } = await apiClient.get<ConversationListResponse>(
      `/marketplace/conversations/?${params}`
    );
    return data;
  },

  detail: async (id: string) => {
    const { data } = await apiClient.get<ConversationSummary>(
      `/marketplace/conversations/${id}/`
    );
    return data;
  },

  /**
   * `since` is a timestamp containing a `+` offset. URLSearchParams encodes it
   * as `%2B`, which is what the server needs — a bare `+` decodes to a space.
   * The backend repairs that case, but relying on it would be sloppy.
   */
  messages: async (id: string, since?: string | null) => {
    const params = new URLSearchParams();
    if (since) params.set('since', since);
    const query = params.toString();
    const { data } = await apiClient.get<MessageThreadResponse>(
      `/marketplace/conversations/${id}/messages/${query ? `?${query}` : ''}`
    );
    return data;
  },

  send: async (id: string, content: string, attachment?: File | null) => {
    if (attachment) {
      const form = new FormData();
      // `content` may be empty when an attachment carries the message.
      if (content) form.append('content', content);
      form.append('attachment', attachment);
      const { data } = await apiClient.post<Message>(
        `/marketplace/conversations/${id}/messages/`,
        form,
        { headers: { 'Content-Type': 'multipart/form-data' } }
      );
      return data;
    }

    const { data } = await apiClient.post<Message>(
      `/marketplace/conversations/${id}/messages/`,
      { content }
    );
    return data;
  },

  markRead: async (id: string) => {
    await apiClient.post(`/marketplace/conversations/${id}/read/`, {});
  },

  /**
   * Attachments live on private storage with no public URL, and participation
   * is re-checked on every download — so this must go through the axios client
   * with its auth header rather than a plain anchor href.
   */
  downloadAttachment: async (url: string) => {
    const { data } = await apiClient.get<Blob>(url, { responseType: 'blob' });
    return data;
  },
};

// ── List ────────────────────────────────────────────────────────────────────

export const useConversationsQuery = (
  status?: ConversationStatus,
  unreadOnly = false,
  options?: Partial<UseQueryOptions<ConversationListResponse>>
) =>
  useQuery({
    queryKey: marketplaceKeys.conversationList(status, unreadOnly),
    queryFn: () => conversationService.list(status, unreadOnly),
    staleTime: 1000 * 15,
    ...options,
  });

export const useConversationQuery = (id?: string) =>
  useQuery({
    queryKey: marketplaceKeys.conversation(id ?? ''),
    queryFn: () => conversationService.detail(id as string),
    enabled: Boolean(id),
    staleTime: 1000 * 30,
  });

// ── Thread ──────────────────────────────────────────────────────────────────

interface ThreadState {
  messages: Message[];
  isLoading: boolean;
  error: string | null;
}

/**
 * Owns the accumulating transcript.
 *
 * This is deliberately not a React Query hook: the thread is not a value that
 * gets refetched and replaced, it is a log that grows. Each poll sends the last
 * cursor and appends whatever came back, so an idle poll costs an empty array
 * rather than the whole history.
 *
 * Polling pauses while the tab is hidden — a backgrounded thread has nobody
 * reading it, and the cursor means nothing is missed when it resumes.
 */
export const useConversationThread = (conversationId?: string) => {
  const [state, setState] = useState<ThreadState>({
    messages: [],
    isLoading: true,
    error: null,
  });

  // Refs rather than state: the poll loop reads these without wanting to be
  // torn down and rebuilt every time a message lands.
  const cursorRef = useRef<string | null>(null);
  const isFetchingRef = useRef(false);

  const poll = useCallback(
    async (isInitial: boolean) => {
      if (!conversationId || isFetchingRef.current) return;
      isFetchingRef.current = true;

      try {
        const data = await conversationService.messages(
          conversationId,
          isInitial ? null : cursorRef.current
        );
        cursorRef.current = data.cursor ?? cursorRef.current;

        setState((previous) => {
          if (isInitial) {
            return { messages: data.results, isLoading: false, error: null };
          }
          if (data.results.length === 0) {
            return previous.isLoading
              ? { ...previous, isLoading: false }
              : previous;
          }
          // Guard against a repeated cursor replaying a message we already have.
          const seen = new Set(previous.messages.map((m) => m.id));
          const fresh = data.results.filter((m) => !seen.has(m.id));
          return {
            messages: [...previous.messages, ...fresh],
            isLoading: false,
            error: null,
          };
        });
      } catch (error) {
        setState((previous) => ({
          ...previous,
          isLoading: false,
          // A failed poll on a thread that already loaded is transient — keep
          // the transcript on screen rather than replacing it with an error.
          error: previous.messages.length
            ? previous.error
            : getApiErrorMessage(
                error,
                'This conversation could not be loaded.'
              ),
        }));
      } finally {
        isFetchingRef.current = false;
      }
    },
    [conversationId]
  );

  useEffect(() => {
    if (!conversationId) return;

    cursorRef.current = null;
    setState({ messages: [], isLoading: true, error: null });
    void poll(true);

    const interval = setInterval(() => {
      if (globalThis.document?.visibilityState === 'hidden') return;
      void poll(false);
    }, THREAD_POLL_INTERVAL);

    return () => clearInterval(interval);
  }, [conversationId, poll]);

  /** Lets the send mutation drop a sent message straight into the transcript. */
  const appendMessage = useCallback((message: Message) => {
    setState((previous) => {
      if (previous.messages.some((m) => m.id === message.id)) return previous;
      return { ...previous, messages: [...previous.messages, message] };
    });
  }, []);

  return { ...state, appendMessage, refresh: () => poll(false) };
};

// ── Writes ──────────────────────────────────────────────────────────────────

export const useSendMessageMutation = (conversationId?: string) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      content,
      attachment,
    }: {
      content: string;
      attachment?: File | null;
    }) => {
      try {
        return await conversationService.send(
          conversationId as string,
          content,
          attachment
        );
      } catch (error) {
        throw new Error(
          getApiErrorMessage(error, 'That message could not be sent.')
        );
      }
    },
    onSuccess: () => {
      // Refresh the list so the preview and ordering follow the new message.
      queryClient.invalidateQueries({
        queryKey: marketplaceKeys.conversations(),
      });
    },
  });
};

export const useMarkConversationReadMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => conversationService.markRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: marketplaceKeys.conversations(),
      });
    },
  });
};
