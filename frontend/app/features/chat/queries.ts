/**
 * Chat data-access — React Query read hooks.
 */

import { useQuery } from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';
import type { Conversation } from '~/lib/types/chat';
import { conversationKeys } from './query-keys';

export const useConversationsQuery = (enabled = true) => {
  return useQuery({
    queryKey: conversationKeys.lists(),
    queryFn: async () => {
      const response = await apiClient.get<Conversation[]>(
        '/chatbot/conversations/'
      );
      return response.data;
    },
    enabled,
    staleTime: 1000 * 60 * 5,
    placeholderData: [],
  });
};

export const useConversationQuery = (
  conversationId: string | null,
  enabled = true
) => {
  return useQuery({
    queryKey: conversationKeys.detail(conversationId || ''),
    queryFn: async () => {
      if (!conversationId) throw new Error('No conversation ID');
      const response = await apiClient.get<Conversation>(
        `/chatbot/conversations/${conversationId}/`
      );
      return response.data;
    },
    enabled: enabled && conversationId !== null,
    staleTime: 1000 * 60 * 2,
  });
};
