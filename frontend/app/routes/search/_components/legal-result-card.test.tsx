import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { LegalSearchResult } from '~/lib/types/research';
import { LegalResultCard } from './legal-result-card';

const result: LegalSearchResult = {
  source_type: 'legislation',
  id: 'provision-1',
  title: 'Stay in case of appeal',
  citation: 'Order 42, rule 6 of the Civil Procedure Rules',
  locator: 'Order 42, rule 6',
  date: '2025-01-01',
  status: 'in_force',
  is_current: true,
  source_url: 'https://new.kenyalaw.org/example',
  snippet: 'No order for stay shall be made unless the court is satisfied.',
  matched_in: 'provision',
  score: 3,
  metadata: { instrument: 'Civil Procedure Rules' },
};

describe('LegalResultCard', () => {
  it('identifies the source and currentness without hiding the citation', () => {
    render(
      <LegalResultCard
        result={result}
        selected={false}
        saved={false}
        canSave
        onSelect={vi.fn()}
        onOpen={vi.fn()}
        onSave={vi.fn()}
      />
    );
    expect(screen.getByText('Legislation')).toBeInTheDocument();
    expect(screen.getByText('Current version')).toBeInTheDocument();
    expect(
      screen.getByText('Order 42, rule 6 of the Civil Procedure Rules')
    ).toBeInTheDocument();
  });

  it('keeps authority selection separate from opening the source', () => {
    const onSelect = vi.fn();
    const onOpen = vi.fn();
    render(
      <LegalResultCard
        result={result}
        selected={false}
        saved={false}
        canSave
        onSelect={onSelect}
        onOpen={onOpen}
        onSave={vi.fn()}
      />
    );
    fireEvent.click(screen.getByLabelText(/select order 42/i));
    expect(onSelect).toHaveBeenCalledWith(result);
    expect(onOpen).not.toHaveBeenCalled();
  });
});
