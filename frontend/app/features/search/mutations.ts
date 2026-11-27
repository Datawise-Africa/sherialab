/**
 * Search React Query mutation hooks.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';
import { searchKeys } from './query-keys';

export const useSaveCaseMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (caseId: string) => {
      await apiClient.post(`/chatbot/cases/${caseId}/save/`);
    },
    onSuccess: (_, caseId) => {
      queryClient.invalidateQueries({
        queryKey: searchKeys.caseDetail(caseId),
      });
      queryClient.invalidateQueries({ queryKey: searchKeys.saved() });
      queryClient.invalidateQueries({ queryKey: searchKeys.cases() });
    },
  });
};

export const useUnsaveCaseMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (caseId: string) => {
      await apiClient.delete(`/chatbot/cases/${caseId}/save/`);
    },
    onSuccess: (_, caseId) => {
      queryClient.invalidateQueries({
        queryKey: searchKeys.caseDetail(caseId),
      });
      queryClient.invalidateQueries({ queryKey: searchKeys.saved() });
      queryClient.invalidateQueries({ queryKey: searchKeys.cases() });
    },
  });
};
