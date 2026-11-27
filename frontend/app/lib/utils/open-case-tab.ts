/**
 * Open our own focused case preview page in a new browser tab.
 *
 * Previously this redirected to the external Kenya Law `source_url`.
 * We now keep users in-product by opening `/cases/:id`, which renders
 * everything we pull for the case. The original Kenya Law source is
 * still reachable as a secondary link on that page.
 */

import type { SearchCase } from '~/lib/types/search';
import { normalizeCaseId } from './text';

export function openCaseInNewTab(item: SearchCase) {
  const id = normalizeCaseId(item.id);
  if (!id) return;
  window.open(
    `/cases/${encodeURIComponent(id)}`,
    '_blank',
    'noopener,noreferrer'
  );
}
