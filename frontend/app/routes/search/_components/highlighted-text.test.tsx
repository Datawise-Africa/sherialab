import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import { HighlightedText, MarkedText } from './highlighted-text';

describe('HighlightedText', () => {
  it('marks the matched words and keeps the surrounding text', () => {
    const { container } = render(
      <HighlightedText value="<mark>Abdallah</mark> v Republic" />
    );

    const marks = container.querySelectorAll('mark');
    expect(marks).toHaveLength(1);
    expect(marks[0].textContent).toBe('Abdallah');
    expect(container.textContent).toBe('Abdallah v Republic');
  });

  it('marks every occurrence, not just the first', () => {
    const { container } = render(
      <HighlightedText value="<mark>Kajiado</mark> County v <mark>Kajiado</mark> Assembly" />
    );

    expect(container.querySelectorAll('mark')).toHaveLength(2);
  });

  it('falls back when the server marked nothing', () => {
    render(<HighlightedText value={null} fallback="Plain case title" />);
    expect(screen.getByText('Plain case title')).toBeInTheDocument();
  });

  it('renders markup in the judgment text as text, never as elements', () => {
    /*
     * `ts_headline` does not escape the source it excerpts, so whatever a
     * judgment happens to contain comes back verbatim. Rendering this through
     * dangerouslySetInnerHTML would make every case in the corpus an injection
     * vector; parsing means the only element that can appear is `mark`.
     */
    const { container } = render(
      <HighlightedText value='<mark>Abdallah</mark> <img src=x onerror="alert(1)"> v Republic' />
    );

    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelectorAll('mark')).toHaveLength(1);
    expect(container.textContent).toContain('<img src=x onerror="alert(1)">');
  });

  it('does not carry regex state between renders', () => {
    // The matcher is a module-level /g regex; a stale lastIndex would make the
    // second render silently drop its first match.
    const first = render(
      <HighlightedText value="<mark>Koome</mark> v State" />
    );
    expect(first.container.querySelectorAll('mark')).toHaveLength(1);

    const second = render(
      <HighlightedText value="<mark>Koome</mark> v State" />
    );
    expect(second.container.querySelectorAll('mark')).toHaveLength(1);
  });
});

describe('MarkedText', () => {
  it('marks every occurrence of a typed term, case-insensitively', () => {
    const { container } = render(
      <MarkedText
        text="Mohammed v Republic, cited in Mohammed & another"
        terms={['mohammed']}
      />
    );

    const marks = container.querySelectorAll('mark');
    expect(marks).toHaveLength(2);
    expect(marks[0].textContent).toBe('Mohammed');
  });

  it('marks each word of a multi-word query', () => {
    const { container } = render(
      <MarkedText
        text="County Government of Kajiado v Ole Sipitiek"
        terms={['County', 'Government', 'Kajiado']}
      />
    );

    expect(
      [...container.querySelectorAll('mark')].map((m) => m.textContent)
    ).toEqual(['County', 'Government', 'Kajiado']);
  });

  it('preserves the original casing of what it marks', () => {
    const { container } = render(
      <MarkedText text="KOOME, CJ" terms={['koome']} />
    );

    expect(container.querySelector('mark')?.textContent).toBe('KOOME');
    expect(container.textContent).toBe('KOOME, CJ');
  });

  it('treats regex metacharacters in a query as literal text', () => {
    // A query like "R (on the application of...)" must not blow up or match
    // everything — the parentheses are characters the user typed, not syntax.
    const { container } = render(
      <MarkedText text="Petition E022 (2024) of Kenya" terms={['(2024)']} />
    );

    expect(container.querySelector('mark')?.textContent).toBe('(2024)');
    expect(container.textContent).toBe('Petition E022 (2024) of Kenya');
  });

  it('leaves text untouched when nothing was searched', () => {
    const { container } = render(
      <MarkedText text="Wetinda v Republic" terms={[]} />
    );

    expect(container.querySelectorAll('mark')).toHaveLength(0);
    expect(container.textContent).toBe('Wetinda v Republic');
  });
});
