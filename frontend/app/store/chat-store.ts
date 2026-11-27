// Chat state is now managed by Redux. Use chatSlice from ~/store/slices/chat-slice.
// This file re-exports the types and selector hooks for backward compatibility.
export type { ChatConfig, ChatSession, Message } from './slices/chat-slice';

export {
  setCurrentSession,
  setLoading,
  updateConfig,
  resetConfig,
  toggleSettings,
  setSearchQuery,
  setSessions,
  addLocalMessage,
  loadConversations,
  createNewChat,
  loadSession,
  sendChatMessage,
  streamMessage,
  deleteSession,
  renameSession,
} from './slices/chat-slice';

import { createSelector } from '@reduxjs/toolkit';
import { useAppDispatch, useAppSelector } from '~/store/hooks';
import type { RootState } from '~/store';
import {
  loadConversations as _loadConversations,
  createNewChat as _createNewChat,
  loadSession as _loadSession,
  sendChatMessage as _sendMessage,
  streamMessage as _streamMessage,
  deleteSession as _deleteSession,
  renameSession as _renameSession,
  setCurrentSession,
  setLoading,
  updateConfig,
  resetConfig,
  toggleSettings,
  setSearchQuery,
  setSessions,
  addLocalMessage,
} from './slices/chat-slice';
import type { ChatConfig, ChatSession, Message } from './slices/chat-slice';

/**
 * Backward-compatible useChatStore hook — exposes the same shape as the
 * old Zustand store so call-sites require minimal changes.
 */
export function useChatStore() {
  const dispatch = useAppDispatch();
  const chat = useAppSelector((s) => s.chat);

  return {
    ...chat,
    loadConversations: () => dispatch(_loadConversations()),
    createNewChat: (title?: string) => dispatch(_createNewChat(title)).unwrap(),
    setCurrentSession: (id: string) => dispatch(setCurrentSession(id)),
    loadSession: (id: string) => dispatch(_loadSession(id)).unwrap(),
    sendMessage: (sessionId: string, query: string) =>
      dispatch(_sendMessage({ sessionId, query })).unwrap(),
    streamMessage: (sessionId: string, query: string, attachments?: File[]) =>
      dispatch(_streamMessage({ sessionId, query, attachments })).unwrap(),
    setLoading: (loading: boolean) => dispatch(setLoading(loading)),
    deleteSession: (id: string) => dispatch(_deleteSession(id)),
    renameSession: (id: string, newTitle: string) =>
      dispatch(_renameSession({ sessionId: id, newTitle })),
    updateConfig: (cfg: Partial<ChatConfig>) => dispatch(updateConfig(cfg)),
    resetConfig: () => dispatch(resetConfig()),
    toggleSettings: () => dispatch(toggleSettings()),
    setSearchQuery: (q: string) => dispatch(setSearchQuery(q)),
    setSessions: (sessions: ChatSession[]) => dispatch(setSessions(sessions)),
    addLocalMessage: (sessionId: string, message: Message) =>
      dispatch(addLocalMessage({ sessionId, message })),
  };
}

export const useCurrentSessionId = () =>
  useAppSelector((s) => s.chat.currentSessionId);
export const useSessions = () => useAppSelector((s) => s.chat.sessions);
export const useSearchQuery = () => useAppSelector((s) => s.chat.searchQuery);
export const useIsLoading = () => useAppSelector((s) => s.chat.isLoading);
export const useThinkingActivity = () =>
  useAppSelector((s) => s.chat.thinkingActivity);
export const useShowSettings = () => useAppSelector((s) => s.chat.showSettings);
export const useConfig = () => useAppSelector((s) => s.chat.config);

export const useCurrentSession = () =>
  useAppSelector((s) => {
    const { sessions, currentSessionId } = s.chat;
    return sessions.find((session) => session.id === currentSessionId) ?? null;
  });

const EMPTY_MESSAGES: Message[] = [];

const selectCurrentSessionMessages = createSelector(
  (s: RootState) => s.chat.sessions,
  (s: RootState) => s.chat.currentSessionId,
  (sessions, currentSessionId) =>
    sessions.find((s) => s.id === currentSessionId)?.messages ?? EMPTY_MESSAGES
);

const selectFilteredSessions = createSelector(
  (s: RootState) => s.chat.sessions,
  (s: RootState) => s.chat.searchQuery,
  (sessions, searchQuery) => {
    // redux-persist rehydrates whatever shape was on disk, which can predate a
    // field being added — an older stored `chat` slice has no `searchQuery`,
    // and `.trim()` on it took the whole chat page down with an error boundary.
    const query = searchQuery ?? '';
    if (!query.trim()) return sessions;
    const q = query.toLowerCase();
    return sessions.filter(
      (session) =>
        session.title.toLowerCase().includes(q) ||
        session.messages.some((msg) => msg.content.toLowerCase().includes(q))
    );
  }
);

export const useCurrentSessionMessages = () =>
  useAppSelector(selectCurrentSessionMessages);

export const useCurrentSessionMessagesCount = () =>
  useAppSelector((s) => {
    const { sessions, currentSessionId } = s.chat;
    return (
      sessions.find((session) => session.id === currentSessionId)?.messages
        .length ?? 0
    );
  });

export const useFilteredSessions = () => useAppSelector(selectFilteredSessions);
