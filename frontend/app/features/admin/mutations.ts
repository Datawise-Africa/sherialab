import { useMutation, useQueryClient } from '@tanstack/react-query';
import axios from 'axios';
import { apiClient } from '~/lib/api/client';
import type { FeedbackResponse } from '~/lib/schema/admin.schema';
import { adminKeys } from './query-keys';

export class FeedbackAlreadySubmittedError extends Error {
  constructor() {
    super('Feedback has already been submitted for this response.');
    this.name = 'FeedbackAlreadySubmittedError';
  }
}

export const useSubmitFeedbackMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      interactionId,
      liked,
    }: {
      interactionId: string;
      liked: boolean;
    }) => {
      try {
        const response = await apiClient.post<FeedbackResponse>(
          `/admin/interactions/${interactionId}/feedback/`,
          { liked }
        );
        return response.data;
      } catch (error) {
        if (axios.isAxiosError(error) && error.response?.status === 409) {
          throw new FeedbackAlreadySubmittedError();
        }
        throw error;
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: adminKeys.stats() });
      queryClient.invalidateQueries({ queryKey: adminKeys.chatLogs() });
    },
  });
};
