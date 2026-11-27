/**
 * `/firms` — the law firm directory (spec §82).
 */

import { generateSEOTags } from '~/lib/utils/seo';
import { DirectoryPage } from './directory';

export function meta() {
  return generateSEOTags({
    title: 'Law Firms in Kenya',
    description:
      'Browse law firms across Kenya by practice area, county and language. Compare teams and offices, free to browse and contact.',
    url: '/firms',
    keywords: 'law firms Kenya, legal practices Kenya, advocates firms',
  });
}

export default function FirmsDirectory() {
  return (
    <DirectoryPage
      type="firms"
      title="Law Firms"
      subtitle="Established practices across Kenya, verified by Sheria Lab."
      searchPlaceholder="Search by firm name, practice area or county"
    />
  );
}
