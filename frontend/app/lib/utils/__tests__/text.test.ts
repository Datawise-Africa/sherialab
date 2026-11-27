import { describe, expect, it } from 'vitest';
import {
  stripMarkdown,
  formatLabel,
  formatFieldValue,
  escapeHtml,
  isSafeUrl,
  pickText,
  dedupeTextValues,
  normalizeCaseId,
  getInitials,
} from '../text';

describe('formatLabel', () => {
  it('converts snake_case to Title Case', () => {
    expect(formatLabel('case_number')).toBe('Case Number');
  });

  it('handles single word', () => {
    expect(formatLabel('title')).toBe('Title');
  });
});

describe('formatFieldValue', () => {
  it('returns dash for null/undefined/empty', () => {
    expect(formatFieldValue(null)).toBe('—');
    expect(formatFieldValue(undefined)).toBe('—');
    expect(formatFieldValue('')).toBe('—');
  });

  it('joins arrays with comma', () => {
    expect(formatFieldValue(['a', 'b'])).toBe('a, b');
  });

  it('stringifies objects', () => {
    expect(formatFieldValue({ a: 1 })).toBe(JSON.stringify({ a: 1 }, null, 2));
  });

  it('converts primitives to string', () => {
    expect(formatFieldValue(42)).toBe('42');
    expect(formatFieldValue('hello')).toBe('hello');
  });
});

describe('escapeHtml', () => {
  it('escapes HTML entities', () => {
    expect(escapeHtml('<script>"alert&\'</script>')).toBe(
      '&lt;script&gt;&quot;alert&amp;&#39;&lt;/script&gt;'
    );
  });
});

describe('isSafeUrl', () => {
  it('allows http and https', () => {
    expect(isSafeUrl('https://example.com')).toBe(true);
    expect(isSafeUrl('http://example.com')).toBe(true);
  });

  it('rejects other protocols', () => {
    expect(isSafeUrl('javascript:alert(1)')).toBe(false);
    expect(isSafeUrl('data:text/html,<h1>hi</h1>')).toBe(false);
  });

  it('rejects invalid URLs', () => {
    expect(isSafeUrl('not a url')).toBe(false);
  });
});

describe('pickText', () => {
  it('returns first non-empty string', () => {
    expect(pickText(undefined, '', 'hello', 'world')).toBe('hello');
  });

  it('converts numbers to string', () => {
    expect(pickText(null, 42)).toBe('42');
  });

  it('returns empty string when all empty', () => {
    expect(pickText(undefined, null, '')).toBe('');
  });
});

describe('dedupeTextValues', () => {
  it('removes case-insensitive duplicates', () => {
    expect(dedupeTextValues(['Hello', 'hello', 'World'])).toEqual([
      'Hello',
      'World',
    ]);
  });

  it('trims and skips empty strings', () => {
    expect(dedupeTextValues(['  a  ', '', '  '])).toEqual(['a']);
  });
});

describe('normalizeCaseId', () => {
  it('converts number to string', () => {
    expect(normalizeCaseId(123)).toBe('123');
  });

  it('passes string through', () => {
    expect(normalizeCaseId('abc')).toBe('abc');
  });
});

describe('stripMarkdown', () => {
  it('drops the syntax the chat-log previews were showing', () => {
    expect(
      stripMarkdown(
        '## Requirements\n\n**Article 47 – Fair Administrative Action** is _clear_.'
      )
    ).toBe('Requirements Article 47 – Fair Administrative Action is clear.');
  });

  it('keeps link and image text, not their targets', () => {
    expect(stripMarkdown('See [the ruling](https://example.com/x).')).toBe(
      'See the ruling.'
    );
    expect(stripMarkdown('![seal](https://example.com/s.png) above')).toBe(
      'seal above'
    );
  });

  it('removes fenced code rather than inlining it', () => {
    expect(stripMarkdown('Before\n```\nrm -rf /\n```\nAfter')).toBe(
      'Before After'
    );
  });

  it('flattens lists and quotes into one line', () => {
    expect(stripMarkdown('- one\n- two\n\n> quoted\n\n1. first')).toBe(
      'one two quoted first'
    );
  });

  it('leaves plain text alone', () => {
    expect(stripMarkdown('No syntax here at all')).toBe(
      'No syntax here at all'
    );
  });
});

describe('getInitials', () => {
  it('takes the first two words', () => {
    expect(getInitials('Asha Njeri')).toBe('AN');
    expect(getInitials('Mary Jane Watson')).toBe('MJ');
  });

  it('skips a title', () => {
    expect(getInitials('Dr. Asha Njeri')).toBe('AN');
    expect(getInitials('Adv Omar Hassan')).toBe('OH');
  });

  it('copes with one word and with nothing', () => {
    expect(getInitials('Cher')).toBe('C');
    expect(getInitials('   ')).toBe('');
  });
});
