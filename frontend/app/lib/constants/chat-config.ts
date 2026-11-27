export const chatConfigDefaults = {
  audience: 'auto' as const,
  responseStyle: 'formal' as const,
  detailLevel: 'moderate' as const,
  includeExamples: true,
  includeCaseLaw: true,
  includeProcedures: true,
  language: 'english' as const,
  focusArea: 'all' as const,
  responseLength: 'medium' as const,
} as const;
