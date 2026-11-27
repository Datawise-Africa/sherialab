/**
 * Marketplace query keys.
 *
 * Hierarchical so a broad invalidation cascades: invalidating `taxonomy()`
 * clears every reference list, `discovery()` clears search and both
 * directories. Keys take the same arguments as the hooks that use them, so a
 * mutation can target exactly one profile without guessing at the shape.
 */

import type { MarketplaceFilters } from '~/lib/types/marketplace';

export const marketplaceKeys = {
  all: ['marketplace'] as const,

  taxonomy: () => [...marketplaceKeys.all, 'taxonomy'] as const,
  practiceAreas: (withSpecializations = false) =>
    [
      ...marketplaceKeys.taxonomy(),
      'practice-areas',
      withSpecializations,
    ] as const,
  specializations: (practiceArea?: string) =>
    [
      ...marketplaceKeys.taxonomy(),
      'specializations',
      practiceArea ?? 'all',
    ] as const,
  languages: () => [...marketplaceKeys.taxonomy(), 'languages'] as const,
  counties: () => [...marketplaceKeys.taxonomy(), 'counties'] as const,
  positions: () => [...marketplaceKeys.taxonomy(), 'positions'] as const,
  documentTypes: (appliesTo?: 'lawyer' | 'firm') =>
    [
      ...marketplaceKeys.taxonomy(),
      'document-types',
      appliesTo ?? 'all',
    ] as const,

  // Applications are their own space: approving one creates a profile, so the
  // decision invalidates this *and* discovery, and a shared prefix would make
  // that a single over-broad sweep.
  applications: () => [...marketplaceKeys.all, 'applications'] as const,
  applicationQueue: (filters: object = {}) =>
    [...marketplaceKeys.applications(), 'queue', filters] as const,
  application: (id: string) =>
    [...marketplaceKeys.applications(), 'detail', id] as const,

  discovery: () => [...marketplaceKeys.all, 'discovery'] as const,
  search: (filters: MarketplaceFilters) =>
    [...marketplaceKeys.discovery(), 'search', filters] as const,

  lawyer: (id: string) => [...marketplaceKeys.all, 'lawyer', id] as const,
  firm: (id: string) => [...marketplaceKeys.all, 'firm', id] as const,

  reviews: (type: 'lawyer' | 'firm', id: string, page: number) =>
    [...marketplaceKeys.all, 'reviews', type, id, page] as const,

  // Requests split outbox from inbox: accepting a request has to refresh the
  // professional's queue without touching the client's list, and vice versa.
  requests: () => [...marketplaceKeys.all, 'requests'] as const,
  outbox: (status?: string, page = 1) =>
    [...marketplaceKeys.requests(), 'outbox', status ?? 'all', page] as const,
  inbox: (status?: string, page = 1) =>
    [...marketplaceKeys.requests(), 'inbox', status ?? 'all', page] as const,
  request: (id: string) =>
    [...marketplaceKeys.requests(), 'detail', id] as const,

  // The thread itself is not cached under React Query — it is a cursor feed
  // that accumulates, so it lives in the polling hook. Only the list and the
  // header live here.
  conversations: () => [...marketplaceKeys.all, 'conversations'] as const,
  conversationList: (status?: string, unreadOnly = false) =>
    [
      ...marketplaceKeys.conversations(),
      'list',
      status ?? 'all',
      unreadOnly,
    ] as const,
  conversation: (id: string) =>
    [...marketplaceKeys.conversations(), 'detail', id] as const,

  // `reviews(type, id, page)` above is the *public* list on a profile. These
  // are the signed-in client's own — different endpoint, different shape.
  myReviews: () => [...marketplaceKeys.all, 'my-reviews'] as const,
  myReviewList: (page = 1) => [...marketplaceKeys.myReviews(), page] as const,
  eligibleEngagements: () =>
    [...marketplaceKeys.all, 'eligible-engagements'] as const,
} as const;
