import { describe, expect, it } from 'vitest';
import { softenLineBreaks } from './markdown-renderer';

describe('softenLineBreaks', () => {
  it('turns a stray <br> into a real line break', () => {
    expect(softenLineBreaks('First<br>Second')).toBe('First\nSecond');
    expect(softenLineBreaks('First<br />Second')).toBe('First\nSecond');
  });

  it('uses a space inside a table row, which cannot hold a newline', () => {
    const row = '| High Court | Unlimited jurisdiction <br>• Supervisory |';
    expect(softenLineBreaks(row)).toBe(
      '| High Court | Unlimited jurisdiction • Supervisory |'
    );
  });

  it('leaves fenced code alone', () => {
    const code = 'Text<br>after\n```html\n<br>\n```\n';
    expect(softenLineBreaks(code)).toBe('Text\nafter\n```html\n<br>\n```\n');
  });

  it('passes ordinary markdown through untouched', () => {
    const md = '## Heading\n\n| a | b |\n| - | - |\n| 1 | 2 |\n';
    expect(softenLineBreaks(md)).toBe(md);
  });
});
