/**
 * `/lawyers` — the advocate directory (spec §82).
 */

import { generateSEOTags } from '~/lib/utils/seo';
import { DirectoryPage } from './directory';

export function meta() {
  return generateSEOTags({
    title: 'Advocates in Kenya',
    description:
      'Browse verified advocates across Kenya by practice area, county and language. Free to browse and contact.',
    url: '/lawyers',
    keywords: 'advocates Kenya, lawyers Kenya, legal representation',
  });
}

export default function LawyersDirectory() {
  return (
    <DirectoryPage
      type="lawyers"
      title="Advocates"
      subtitle="Individual advocates practising across Kenya, verified by Sheria Lab."
      searchPlaceholder="Search by name, title or practice area"
    />
  );
}
