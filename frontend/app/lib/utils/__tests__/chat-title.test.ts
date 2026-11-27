import { describe, expect, it } from 'vitest';
import {
  DEFAULT_CHAT_TITLE,
  generateChatTitle,
  isDefaultChatTitle,
} from '../chat-title';

describe('generateChatTitle', () => {
  it.each([
    [
      'What are the requirements for filing a divorce in Kenya?',
      'Requirements for Filing Divorce in Kenya',
    ],
    [
      'Can my landlord evict me without notice?',
      'Landlord Evict without Notice',
    ],
    [
      'Hi, can you please tell me about the land registration process?',
      'Land Registration Process',
    ],
    ['How do I register a company with KRA?', 'Register Company with KRA'],
    [
      'What does Article 47 of the Constitution say about fair administrative action?',
      'Article 47 of Constitution about Fair Administrative Action',
    ],
    ['I want to know about bail terms', 'Bail Terms'],
  ])('names %j as %j', (question, title) => {
    expect(generateChatTitle(question)).toBe(title);
  });

  it('ignores follow-up sentences', () => {
    expect(
      generateChatTitle(
        'Explain adverse possession. My uncle has lived there for years.'
      )
    ).toBe('Adverse Possession');
  });

  it('caps the title length at a word boundary', () => {
    const title = generateChatTitle(
      'Explain constitutional implications regarding devolved governance structures nationwide'
    );
    expect(title.length).toBeLessThanOrEqual(60);
    expect(title.endsWith(' ')).toBe(false);
  });

  it('strips markdown and links', () => {
    expect(
      generateChatTitle(
        '**Summarise** https://example.com/case the `Employment Act`'
      )
    ).toBe('Summarise Employment Act');
  });

  it('falls back to the opening words when everything is filler', () => {
    expect(generateChatTitle('Hi, how are you?')).toBe('Hi, How Are You');
  });

  it('returns the default for empty input', () => {
    expect(generateChatTitle('   ')).toBe(DEFAULT_CHAT_TITLE);
  });
});

describe('isDefaultChatTitle', () => {
  it('treats blank and "New Chat" in any case as unnamed', () => {
    expect(isDefaultChatTitle('')).toBe(true);
    expect(isDefaultChatTitle(undefined)).toBe(true);
    expect(isDefaultChatTitle('new chat')).toBe(true);
    expect(isDefaultChatTitle('Tenancy dispute')).toBe(false);
  });
});
