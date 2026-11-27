import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '~/lib/api/client';
import type {
  LegalSearchParams,
  LegalSearchResult,
  ResearchAssistantResponse,
  ResearchIssue,
  ResearchItem,
  ResearchNote,
  ResearchProject,
} from '~/lib/types/research';
import { researchKeys } from './query-keys';

export function useCreateResearchProject() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (payload: {
      title: string;
      description?: string;
      research_question?: string;
    }) =>
      (
        await apiClient.post<ResearchProject>(
          '/chatbot/research/projects/',
          payload
        )
      ).data,
    onSuccess: () =>
      client.invalidateQueries({ queryKey: researchKeys.projects() }),
  });
}

export function useCreateResearchIssue() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({
      projectId,
      title,
    }: {
      projectId: string;
      title: string;
    }) =>
      (
        await apiClient.post<ResearchIssue>(
          `/chatbot/research/projects/${projectId}/issues/`,
          { title }
        )
      ).data,
    onSuccess: (_, variables) =>
      client.invalidateQueries({
        queryKey: researchKeys.project(variables.projectId),
      }),
  });
}

export function useCreateResearchNote() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({
      projectId,
      body,
    }: {
      projectId: string;
      body: string;
    }) =>
      (
        await apiClient.post<ResearchNote>(
          `/chatbot/research/projects/${projectId}/notes/`,
          { body }
        )
      ).data,
    onSuccess: (_, variables) =>
      client.invalidateQueries({
        queryKey: researchKeys.project(variables.projectId),
      }),
  });
}

export function useSaveResearchItem() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({
      projectId,
      source,
    }: {
      projectId: string;
      source: LegalSearchResult;
    }) =>
      (
        await apiClient.post<ResearchItem>(
          `/chatbot/research/projects/${projectId}/items/`,
          { source_type: source.source_type, source_id: source.id }
        )
      ).data,
    onSuccess: (_, variables) => {
      client.invalidateQueries({ queryKey: researchKeys.projects() });
      client.invalidateQueries({
        queryKey: researchKeys.project(variables.projectId),
      });
    },
  });
}

export function useUpdateResearchItem() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({
      itemId,
      projectId: _projectId,
      ...payload
    }: {
      itemId: string;
      projectId: string;
      stance?: ResearchItem['stance'];
      note?: string;
      issue?: string | null;
    }) =>
      (
        await apiClient.patch<ResearchItem>(
          `/chatbot/research/items/${itemId}/`,
          payload
        )
      ).data,
    onSuccess: (_, variables) =>
      client.invalidateQueries({
        queryKey: researchKeys.project(variables.projectId),
      }),
  });
}

export function useRemoveResearchItem() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ itemId }: { itemId: string; projectId: string }) => {
      await apiClient.delete(`/chatbot/research/items/${itemId}/`);
    },
    onSuccess: (_, variables) => {
      client.invalidateQueries({ queryKey: researchKeys.projects() });
      client.invalidateQueries({
        queryKey: researchKeys.project(variables.projectId),
      });
    },
  });
}

export function useSaveResearchSearch() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({
      projectId,
      name,
      params,
    }: {
      projectId: string;
      name: string;
      params: LegalSearchParams;
    }) =>
      (
        await apiClient.post(
          `/chatbot/research/projects/${projectId}/saved-searches/`,
          {
            name,
            query: params.q ?? '',
            source_types: params.source_types ?? [],
            filters: params,
          }
        )
      ).data,
    onSuccess: (_, variables) =>
      client.invalidateQueries({
        queryKey: researchKeys.project(variables.projectId),
      }),
  });
}

export function useResearchAssistant() {
  return useMutation({
    mutationFn: async ({
      query,
      projectId,
      sources,
    }: {
      query: string;
      projectId?: string;
      sources: LegalSearchResult[];
    }) =>
      (
        await apiClient.post<ResearchAssistantResponse>(
          '/chatbot/research/assistant/',
          {
            query,
            project_id: projectId,
            sources: sources.map((source) => ({
              source_type: source.source_type,
              source_id: source.id,
            })),
          }
        )
      ).data,
  });
}

export async function exportResearchProject(projectId: string) {
  return (
    await apiClient.get<{ filename: string; content: string }>(
      `/chatbot/research/projects/${projectId}/export/`
    )
  ).data;
}
