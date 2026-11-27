import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import type { PayloadAction } from '@reduxjs/toolkit';
import { clearAuth } from './auth-slice';
import type { Conversation } from '~/lib/types/chat';
import {
  DEFAULT_CHAT_TITLE,
  generateChatTitle,
  isDefaultChatTitle,
} from '~/lib/utils/chat-title';

// ─── Domain types ──────────────────────────────────────────────────────────────

export interface ChatConfig {
  audience: 'auto' | 'legal_professional' | 'law_student' | 'public';
  responseStyle: 'formal' | 'casual' | 'academic' | 'practical';
  detailLevel: 'brief' | 'moderate' | 'comprehensive';
  includeExamples: boolean;
  includeCaseLaw: boolean;
  includeProcedures: boolean;
  language: 'english' | 'swahili' | 'bilingual';
  focusArea:
    | 'constitutional'
    | 'criminal'
    | 'civil'
    | 'family'
    | 'land'
    | 'employment'
    | 'all';
  responseLength: 'short' | 'medium' | 'long';
}

export interface FileAttachment {
  id: string;
  name: string;
  type: string;
  size: number;
  url?: string;
  uploadedAt: string; // ISO string
}

/**
 * What an answer was based on. The API sends these on the stream's `sources`
 * event and on the final payload; keeping the whole object rather than just
 * the case name is what lets the UI link a citation to the judgment.
 */
export interface MessageSource {
  case: string;
  url?: string;
  source?: string;
}

export interface Message {
  id: string;
  content: string;
  role: 'user' | 'assistant';
  timestamp: string; // ISO string
  /** Case names only — kept for the JSON export's existing shape. */
  caseReferences?: string[];
  sources?: MessageSource[];
  attachments?: FileAttachment[];
  /**
   * Anonymous analytics id for the whole turn (user query + assistant
   * response). Populated on assistant messages created during this page
   * session — may be absent on messages rehydrated from history.
   */
  interactionId?: string;
  /**
   * Reflects whether the user has already submitted feedback for this
   * assistant message in the current page session. Also set to true when
   * the API returns 409 (already submitted by someone on this account).
   */
  feedbackSubmitted?: boolean;
  /**
   * Indicates which feedback the user submitted so the UI can visually
   * distinguish liked vs disliked.
   */
  feedbackLiked?: boolean;
  /**
   * True while an assistant message is still being streamed token-by-token.
   * Drives the in-bubble typing indicator until the first token lands and the
   * disabled state of feedback controls until the turn is finalized.
   */
  streaming?: boolean;
}

export interface ChatSession {
  id: string;
  title: string;
  messages: Message[];
  createdAt: string; // ISO string
  updatedAt: string; // ISO string
  message_count?: number;
}

// ─── Helpers ───────────────────────────────────────────────────────────────────

const defaultConfig: ChatConfig = {
  audience: 'auto',
  responseStyle: 'formal',
  detailLevel: 'moderate',
  includeExamples: true,
  includeCaseLaw: true,
  includeProcedures: true,
  language: 'english',
  focusArea: 'all',
  responseLength: 'medium',
};

function convertConversation(conv: Conversation): ChatSession {
  return {
    id: conv.id,
    title: conv.title,
    messages: (conv.messages ?? []).map((msg) => ({
      id: String(msg.id),
      content: msg.content,
      role: msg.role as 'user' | 'assistant',
      timestamp: msg.created_at,
      caseReferences: msg.sources?.map((s) => s.case) ?? [],
      sources: msg.sources ?? [],
    })),
    createdAt: conv.created_at,
    updatedAt: conv.updated_at,
    message_count: conv.message_count,
  };
}

/** Translate a backend tool frame into the human phrase the typing indicator
 *  narrates. These mirror the agent's actual toolbelt in the pipeline. */
function describeToolActivity(
  name: string,
  args: Record<string, unknown>
): string {
  const query = typeof args.query === 'string' ? args.query : undefined;
  const caseName =
    typeof args.case_name === 'string' ? args.case_name : undefined;
  switch (name) {
    case 'search_cases':
      return query ? `Searching case law — “${query}”…` : 'Searching case law…';
    case 'search_constitution':
      return query
        ? `Consulting the Constitution — “${query}”…`
        : 'Consulting the Constitution of Kenya…';
    case 'lookup_case_by_name':
      return caseName ? `Looking up ${caseName}…` : 'Looking up the case…';
    case 'get_case_details':
      return caseName
        ? `Reading the full judgment in ${caseName}…`
        : 'Reading the full judgment…';
    default:
      return 'Researching legal sources…';
  }
}

// ─── Slice state ───────────────────────────────────────────────────────────────

interface ChatSliceState {
  sessions: ChatSession[];
  currentSessionId: string | null;
  isLoading: boolean;
  /** What the assistant is doing right now, from the stream's tool frames
   *  ("Searching case law — 'unlawful eviction'…"). null = no live signal;
   *  the typing indicator then cycles its generic legal phrases. */
  thinkingActivity: string | null;
  config: ChatConfig;
  showSettings: boolean;
  searchQuery: string;
}

const initialState: ChatSliceState = {
  sessions: [],
  currentSessionId: null,
  isLoading: false,
  thinkingActivity: null,
  config: defaultConfig,
  showSettings: false,
  searchQuery: '',
};

// ─── Helpers ──────────────────────────────────────────────────────────────────

type AuthState = { isAuthenticated: boolean };
type RootStateShape = { auth: AuthState; chat: ChatSliceState };

function getAuth(getState: () => unknown): AuthState {
  return (getState() as RootStateShape).auth;
}

// ─── Async thunks ──────────────────────────────────────────────────────────────

/**
 * Load saved conversations (authenticated users only).
 * Non-auth users get an empty list — their sessions live only in Redux
 * for the current page session and disappear on refresh.
 */
export const loadConversations = createAsyncThunk(
  'chat/loadConversations',
  async (_: void, { getState, rejectWithValue }) => {
    try {
      const auth = getAuth(getState);
      if (!auth.isAuthenticated) {
        return [] as ChatSession[];
      }
      const { apiClient } = await import('~/lib/api/client');
      const response = await apiClient.get<Conversation[]>(
        '/chatbot/conversations/'
      );
      return response.data.map(convertConversation);
    } catch (error) {
      return rejectWithValue(
        error instanceof Error ? error.message : 'Failed to load conversations'
      );
    }
  }
);

/**
 * Create a new conversation. The same endpoint works for both
 * authenticated and non-authenticated users — the backend decides
 * whether to persist.
 */
export const createNewChat = createAsyncThunk(
  'chat/createNewChat',
  async (title: string | undefined, { rejectWithValue }) => {
    try {
      const { apiClient } = await import('~/lib/api/client');
      const response = await apiClient.post<Conversation>(
        '/chatbot/conversations/',
        {
          title: title ?? DEFAULT_CHAT_TITLE,
        }
      );
      return convertConversation(response.data);
    } catch (error) {
      return rejectWithValue(
        error instanceof Error ? error.message : 'Failed to create chat'
      );
    }
  }
);

export const loadSession = createAsyncThunk(
  'chat/loadSession',
  async (sessionId: string, { getState, rejectWithValue }) => {
    try {
      const auth = getAuth(getState);
      if (!auth.isAuthenticated) {
        const rootState = getState() as RootStateShape;
        const existing = rootState.chat.sessions.find(
          (s) => s.id === sessionId
        );
        if (!existing) throw new Error(`Session ${sessionId} not found`);
        return existing;
      }
      const { apiClient } = await import('~/lib/api/client');
      const response = await apiClient.get<Conversation>(
        `/chatbot/conversations/${sessionId}/`
      );
      return convertConversation(response.data);
    } catch (error) {
      return rejectWithValue(
        error instanceof Error ? error.message : 'Failed to load session'
      );
    }
  }
);

type SendMessageResponse = {
  user_message: {
    id: string;
    content: string;
    role: string;
    created_at: string;
    sources?: { case: string }[];
  };
  assistant_message: {
    id: string;
    content: string;
    role: string;
    created_at: string;
    sources?: { case: string }[];
  };
  interaction_id?: string;
};

/**
 * Send a message. Same endpoint for all users — backend handles
 * persistence for authenticated users.
 */
export const sendChatMessage = createAsyncThunk(
  'chat/sendMessage',
  async (
    { sessionId, query }: { sessionId: string; query: string },
    { getState, rejectWithValue }
  ) => {
    try {
      const rootState = getState() as RootStateShape;
      const session = rootState.chat.sessions.find((s) => s.id === sessionId);
      if (!session) throw new Error(`Session ${sessionId} not found`);

      const { apiClient } = await import('~/lib/api/client');
      const { data: response } = await apiClient.post<SendMessageResponse>(
        `/chatbot/conversations/${sessionId}/messages/`,
        { query }
      );
      return { sessionId, response };
    } catch (error) {
      return rejectWithValue(
        error instanceof Error ? error.message : 'Failed to send message'
      );
    }
  }
);

/**
 * Send a message and stream the assistant's reply token-by-token.
 *
 * Optimistically adds the user bubble and an empty assistant bubble (flagged
 * `streaming`), appends deltas as they arrive, and reconciles ids + sources +
 * interaction id from the final frame. The temporary message ids are only used
 * as React keys and for copy/read-aloud; feedback keys off `interactionId`,
 * which the final frame supplies.
 */
export const streamMessage = createAsyncThunk(
  'chat/streamMessage',
  async (
    {
      sessionId,
      query,
      attachments = [],
    }: { sessionId: string; query: string; attachments?: File[] },
    { getState, dispatch, rejectWithValue }
  ) => {
    const rootState = getState() as RootStateShape;
    const session = rootState.chat.sessions.find((s) => s.id === sessionId);
    if (!session) throw new Error(`Session ${sessionId} not found`);

    // Name the chat from its first question. A chat opened with "New chat"
    // is still unnamed here; one the person already renamed is left alone.
    if (session.messages.length === 0 && isDefaultChatTitle(session.title)) {
      const title = generateChatTitle(query);
      if (!isDefaultChatTitle(title)) {
        // Shown at once; saved in the background. A failed save costs only
        // the name on reload, so it must not hold up the question.
        dispatch(setSessionTitle({ sessionId, title }));
        void dispatch(renameSession({ sessionId, newTitle: title }));
      }
    }

    const now = new Date().toISOString();
    const userMessageId = `local-user-${Date.now()}`;
    const assistantMessageId = `local-assistant-${Date.now()}`;

    dispatch(
      addLocalMessage({
        sessionId,
        message: {
          id: userMessageId,
          content: query,
          role: 'user',
          timestamp: now,
          attachments: attachments.map((file, index) => ({
            id: `${userMessageId}-attachment-${index}`,
            name: file.name,
            type: file.type,
            size: file.size,
            uploadedAt: now,
          })),
        },
      })
    );
    dispatch(
      addLocalMessage({
        sessionId,
        message: {
          id: assistantMessageId,
          content: '',
          role: 'assistant',
          timestamp: now,
          streaming: true,
        },
      })
    );

    try {
      const { streamChatMessage } = await import('~/lib/api/chat-stream');
      await streamChatMessage(
        sessionId,
        query,
        {
          onTool: (name, args) =>
            dispatch(setThinkingActivity(describeToolActivity(name, args))),
          onToken: (text) =>
            dispatch(
              appendStreamingDelta({
                sessionId,
                messageId: assistantMessageId,
                delta: text,
              })
            ),
          onFinal: (data) =>
            dispatch(
              finishStreamingTurn({
                sessionId,
                messageId: assistantMessageId,
                response: data.response,
                sources: data.sources ?? [],
                interactionId: data.interaction_id ?? undefined,
              })
            ),
        },
        undefined,
        { attachments, preferences: rootState.chat.config }
      );
      return { sessionId };
    } catch (error) {
      // Hitting the free limit is not a failure to answer — the auth wall is
      // already on screen explaining it. Leaving "something went wrong
      // generating a response" underneath it blamed the product for a rule it
      // had just stated.
      const { FreeLimitReachedError } = await import('~/lib/api/chat-stream');
      if (error instanceof FreeLimitReachedError) {
        dispatch(
          dropStreamingTurn({ sessionId, messageId: assistantMessageId })
        );
      } else {
        dispatch(
          failStreamingTurn({ sessionId, messageId: assistantMessageId })
        );
      }
      return rejectWithValue(
        error instanceof Error ? error.message : 'Failed to send message'
      );
    } finally {
      // Belt and braces: whatever path the stream took, the bubble stops
      // claiming it is still being written.
      dispatch(
        settleStreamingTurn({ sessionId, messageId: assistantMessageId })
      );
    }
  }
);

export const deleteSession = createAsyncThunk(
  'chat/deleteSession',
  async (sessionId: string, { getState, rejectWithValue }) => {
    try {
      const auth = getAuth(getState);
      if (!auth.isAuthenticated) {
        return sessionId;
      }
      const { apiClient } = await import('~/lib/api/client');
      await apiClient.delete(`/chatbot/conversations/${sessionId}/`);
      return sessionId;
    } catch (error) {
      return rejectWithValue(
        error instanceof Error ? error.message : 'Failed to delete session'
      );
    }
  }
);

export const renameSession = createAsyncThunk(
  'chat/renameSession',
  async (
    { sessionId, newTitle }: { sessionId: string; newTitle: string },
    { getState, rejectWithValue }
  ) => {
    try {
      const auth = getAuth(getState);
      if (auth.isAuthenticated) {
        const { apiClient } = await import('~/lib/api/client');
        await apiClient.patch(`/chatbot/conversations/${sessionId}/`, {
          title: newTitle,
        });
      }
      return { sessionId, newTitle };
    } catch (error) {
      return rejectWithValue(
        error instanceof Error ? error.message : 'Failed to rename session'
      );
    }
  }
);

// ─── Slice ─────────────────────────────────────────────────────────────────────

export const chatSlice = createSlice({
  name: 'chat',
  initialState,
  reducers: {
    setCurrentSession: (state, action: PayloadAction<string>) => {
      state.currentSessionId = action.payload;
    },
    setLoading: (state, action: PayloadAction<boolean>) => {
      state.isLoading = action.payload;
      if (!action.payload) state.thinkingActivity = null;
    },
    setThinkingActivity: (state, action: PayloadAction<string | null>) => {
      state.thinkingActivity = action.payload;
    },
    updateConfig: (state, action: PayloadAction<Partial<ChatConfig>>) => {
      state.config = { ...state.config, ...action.payload };
    },
    resetConfig: (state) => {
      state.config = defaultConfig;
    },
    toggleSettings: (state) => {
      state.showSettings = !state.showSettings;
    },
    setSearchQuery: (state, action: PayloadAction<string>) => {
      state.searchQuery = action.payload;
    },
    setSessions: (state, action: PayloadAction<ChatSession[]>) => {
      state.sessions = action.payload;
    },
    setSessionTitle: (
      state,
      action: PayloadAction<{ sessionId: string; title: string }>
    ) => {
      const { sessionId, title } = action.payload;
      const session = state.sessions.find((s) => s.id === sessionId);
      if (session) session.title = title;
    },
    addLocalMessage: (
      state,
      action: PayloadAction<{ sessionId: string; message: Message }>
    ) => {
      const { sessionId, message } = action.payload;
      const session = state.sessions.find((s) => s.id === sessionId);
      if (session) {
        session.messages.push(message);
        session.updatedAt = new Date().toISOString();
      }
    },
    appendStreamingDelta: (
      state,
      action: PayloadAction<{
        sessionId: string;
        messageId: string;
        delta: string;
      }>
    ) => {
      const { sessionId, messageId, delta } = action.payload;
      const session = state.sessions.find((s) => s.id === sessionId);
      const message = session?.messages.find((m) => m.id === messageId);
      if (message) message.content += delta;
      // Content is arriving — research is over; between reviewed parts the
      // indicator falls back to its generic reviewing phrases.
      state.thinkingActivity = null;
    },
    finishStreamingTurn: (
      state,
      action: PayloadAction<{
        sessionId: string;
        messageId: string;
        response: string;
        sources: MessageSource[];
        interactionId?: string;
      }>
    ) => {
      const { sessionId, messageId, response, sources, interactionId } =
        action.payload;
      const session = state.sessions.find((s) => s.id === sessionId);
      const message = session?.messages.find((m) => m.id === messageId);
      if (!message) return;
      // Streamed tokens are authoritative; fall back to the final `response`
      // for non-streamed replies (greetings / off-topic emit no tokens).
      if (!message.content) message.content = response ?? '';
      message.streaming = false;
      message.caseReferences = sources?.map((s) => s.case) ?? [];
      message.sources = sources ?? [];
      if (interactionId) message.interactionId = interactionId;
      if (session) session.updatedAt = new Date().toISOString();
    },
    /**
     * Last-resort clear for a turn that is no longer running.
     *
     * Dispatched from `streamMessage`'s `finally`, so the flag cannot outlive
     * the request no matter how the stream ended. It used to be cleared only
     * by `finishStreamingTurn` (needs a `final` frame) or `failStreamingTurn`
     * (needs the fetch to throw) — a stream that closed cleanly without a
     * terminal frame hit neither, and the bubble spun on "Still writing…"
     * indefinitely. Idempotent: a turn that already settled is left alone, and
     * a turn dropped by the free-usage wall no longer has a message to find.
     */
    settleStreamingTurn: (
      state,
      action: PayloadAction<{ sessionId: string; messageId: string }>
    ) => {
      const { sessionId, messageId } = action.payload;
      const session = state.sessions.find((s) => s.id === sessionId);
      const message = session?.messages.find((m) => m.id === messageId);
      if (!message?.streaming) return;
      message.streaming = false;
      if (!message.content) {
        message.content =
          'Sorry, something went wrong generating a response. Please try again.';
      }
    },
    failStreamingTurn: (
      state,
      action: PayloadAction<{ sessionId: string; messageId: string }>
    ) => {
      const { sessionId, messageId } = action.payload;
      const session = state.sessions.find((s) => s.id === sessionId);
      const message = session?.messages.find((m) => m.id === messageId);
      if (!message) return;
      message.streaming = false;
      if (!message.content) {
        message.content =
          'Sorry, something went wrong generating a response. Please try again.';
      }
    },
    /**
     * Remove a turn that was never going to produce an answer.
     *
     * Used when the free-usage wall stops a send: the placeholder bubble has
     * nothing to say, and the question stays in the thread above it so the
     * person can see what they asked once they sign in.
     */
    dropStreamingTurn: (
      state,
      action: PayloadAction<{ sessionId: string; messageId: string }>
    ) => {
      const { sessionId, messageId } = action.payload;
      const session = state.sessions.find((s) => s.id === sessionId);
      if (!session) return;
      session.messages = session.messages.filter((m) => m.id !== messageId);
    },
    setMessageFeedback: (
      state,
      action: PayloadAction<{
        interactionId: string;
        liked?: boolean;
      }>
    ) => {
      const { interactionId, liked } = action.payload;
      for (const session of state.sessions) {
        const msg = session.messages.find(
          (m) => m.interactionId === interactionId
        );
        if (msg) {
          msg.feedbackSubmitted = true;
          if (typeof liked === 'boolean') msg.feedbackLiked = liked;
        }
      }
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(loadConversations.pending, (state) => {
        state.isLoading = true;
      })
      .addCase(loadConversations.fulfilled, (state, action) => {
        state.sessions = action.payload;
        if (
          state.currentSessionId &&
          !action.payload.some((s) => s.id === state.currentSessionId)
        ) {
          state.currentSessionId = null;
        }
        state.isLoading = false;
      })
      .addCase(loadConversations.rejected, (state) => {
        state.isLoading = false;
      })

      .addCase(createNewChat.pending, (state) => {
        state.isLoading = true;
      })
      .addCase(createNewChat.fulfilled, (state, action) => {
        state.sessions.unshift(action.payload);
        state.currentSessionId = action.payload.id;
        state.isLoading = false;
      })
      .addCase(createNewChat.rejected, (state) => {
        state.isLoading = false;
      })

      .addCase(loadSession.pending, (state) => {
        state.isLoading = true;
      })
      .addCase(loadSession.fulfilled, (state, action) => {
        const idx = state.sessions.findIndex((s) => s.id === action.payload.id);
        if (idx !== -1) state.sessions[idx] = action.payload;
        state.isLoading = false;
      })
      .addCase(loadSession.rejected, (state) => {
        state.isLoading = false;
      })

      .addCase(sendChatMessage.pending, (state) => {
        state.isLoading = true;
      })
      .addCase(sendChatMessage.fulfilled, (state, action) => {
        const { sessionId, response } = action.payload;
        const session = state.sessions.find((s) => s.id === sessionId);
        if (session) {
          session.messages.push(
            {
              id: String(response.user_message.id),
              content: response.user_message.content,
              role: response.user_message.role as 'user' | 'assistant',
              timestamp: response.user_message.created_at,
              caseReferences: [],
            },
            {
              id: String(response.assistant_message.id),
              content: response.assistant_message.content,
              role: response.assistant_message.role as 'user' | 'assistant',
              timestamp: response.assistant_message.created_at,
              caseReferences:
                response.assistant_message.sources?.map((s) => s.case) ?? [],
              interactionId: response.interaction_id,
            }
          );
          session.updatedAt = new Date().toISOString();
        }
        state.isLoading = false;
      })
      .addCase(sendChatMessage.rejected, (state) => {
        state.isLoading = false;
      })

      .addCase(deleteSession.fulfilled, (state, action) => {
        state.sessions = state.sessions.filter((s) => s.id !== action.payload);
        if (state.currentSessionId === action.payload)
          state.currentSessionId = null;
      })

      .addCase(renameSession.fulfilled, (state, action) => {
        const { sessionId, newTitle } = action.payload;
        const session = state.sessions.find((s) => s.id === sessionId);
        if (session) session.title = newTitle;
      })

      .addCase(clearAuth, (state) => {
        state.sessions = [];
        state.currentSessionId = null;
      });
  },
});

export const {
  setCurrentSession,
  setLoading,
  setThinkingActivity,
  updateConfig,
  resetConfig,
  toggleSettings,
  setSearchQuery,
  setSessions,
  setSessionTitle,
  addLocalMessage,
  appendStreamingDelta,
  finishStreamingTurn,
  settleStreamingTurn,
  failStreamingTurn,
  dropStreamingTurn,
  setMessageFeedback,
} = chatSlice.actions;
export default chatSlice.reducer;
