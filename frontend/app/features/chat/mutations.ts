/**
 * Chat React Query mutation hooks.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';
import type { Conversation, SendMessageResponse } from '~/lib/types/chat';
import { DEFAULT_CHAT_TITLE } from '~/lib/utils/chat-title';
import { useChatStore } from '~/store/chat-store';
import { conversationKeys } from './query-keys';

export const useCreateConversationMutation = () => {
  const queryClient = useQueryClient();
  const { createNewChat } = useChatStore();

  return useMutation({
    mutationFn: async (title?: string) => {
      const response = await apiClient.post<Conversation>(
        '/chatbot/conversations/',
        { title: title || DEFAULT_CHAT_TITLE }
      );
      return response.data;
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({
        queryKey: conversationKeys.lists(),
      });
      createNewChat(data.title);
    },
  });
};

export const useSendMessageMutation = () => {
  const queryClient = useQueryClient();
  const { sendMessage } = useChatStore();

  return useMutation({
    mutationFn: async ({
      conversationId,
      query,
    }: {
      conversationId: string;
      query: string;
    }) => {
      const response = await apiClient.post<SendMessageResponse>(
        `/chatbot/conversations/${conversationId}/messages/`,
        { query }
      );
      return response.data;
    },
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({
        queryKey: conversationKeys.detail(variables.conversationId),
      });
      sendMessage(variables.conversationId, variables.query);
    },
  });
};

export const useUpdateConversationTitleMutation = () => {
  const queryClient = useQueryClient();
  const { renameSession } = useChatStore();

  return useMutation({
    mutationFn: async ({
      conversationId,
      title,
    }: {
      conversationId: string;
      title: string;
    }) => {
      const response = await apiClient.patch<Conversation>(
        `/chatbot/conversations/${conversationId}/`,
        { title }
      );
      return response.data;
    },
    onSuccess: (data, variables) => {
      queryClient.setQueryData(
        conversationKeys.detail(variables.conversationId),
        data
      );
      queryClient.invalidateQueries({
        queryKey: conversationKeys.lists(),
      });
      renameSession(variables.conversationId, variables.title);
    },
  });
};

export const useDeleteConversationMutation = () => {
  const queryClient = useQueryClient();
  const { deleteSession } = useChatStore();

  return useMutation({
    mutationFn: async (conversationId: string) => {
      await apiClient.delete(`/chatbot/conversations/${conversationId}/`);
    },
    onSuccess: (_, conversationId) => {
      queryClient.removeQueries({
        queryKey: conversationKeys.detail(conversationId),
      });
      queryClient.invalidateQueries({
        queryKey: conversationKeys.lists(),
      });
      deleteSession(conversationId);
    },
  });
};
